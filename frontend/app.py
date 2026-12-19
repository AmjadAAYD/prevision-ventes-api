"""Streamlit interface for PrevVentes API (Mini-Projet 04)."""
from __future__ import annotations

import io
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

from api_client import ApiError, PrevVentesClient

load_dotenv()

st.set_page_config(
    page_title="PrevVentes | Prevision commerciale",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean editorial styling (no clutter, high contrast, single vermilion accent)
st.markdown(
    """
    <style>
      .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
      div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid rgba(20,20,19,0.12);
        border-radius: 6px;
        padding: 14px 16px;
      }
      div[data-testid="stMetricLabel"] {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #55524C;
      }
      div[data-testid="stMetricValue"] {
        font-size: 1.55rem;
        font-weight: 700;
        color: #141413;
      }
      .pv-banner {
        background: #ECE9E2;
        border-left: 3px solid #E03E1A;
        padding: 10px 14px;
        border-radius: 4px;
        font-size: 0.88rem;
        color: #2A2926;
        margin-bottom: 1rem;
      }
      .pv-tag {
        display: inline-block;
        padding: 2px 8px;
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        border-radius: 3px;
        background: #141413;
        color: #F7F6F2;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

if "token" not in st.session_state:
    st.session_state.token = None
if "user" not in st.session_state:
    st.session_state.user = None
if "last_forecast" not in st.session_state:
    st.session_state.last_forecast = None


def get_client() -> PrevVentesClient:
    return PrevVentesClient(base_url=API_BASE_URL, token=st.session_state.token)


def show_api_error(exc: ApiError) -> None:
    st.error(f"[{exc.status_code or 'RESEAU'} | {exc.code}] {exc.message}")
    if exc.details:
        with st.expander("Details retournes par l'API"):
            st.json(exc.details)


def layout_chart(fig: go.Figure, title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#141413")),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color="#141413", size=12),
        margin=dict(l=48, r=24, t=64, b=44),
        yaxis=dict(title=y_title, gridcolor="rgba(20,20,19,0.08)", zerolinecolor="rgba(20,20,19,0.2)"),
        xaxis=dict(gridcolor="rgba(20,20,19,0.06)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
    )
    return fig


def render_sidebar() -> str:
    with st.sidebar:
        st.markdown("### PREVVENTES")
        st.caption("Mini-Projet 04 | FastAPI + scikit-learn + Streamlit")
        st.divider()

        client = get_client()
        try:
            health = client.health()
            st.success(f"API active | {health['sales_rows']:,} ventes".replace(",", " "))
            if health.get("active_model"):
                st.caption(f"Modele actif : `{health['active_model']}`")
        except ApiError:
            st.error("API indisponible")

        if st.session_state.user:
            u = st.session_state.user
            st.markdown(
                f"<span class='pv-tag'>{u['role']}</span> &nbsp; **{u['username']}**",
                unsafe_allow_html=True,
            )
            st.write("")
            pages = [
                "Tableau de bord",
                "Previsions & scenarios",
                "Alertes de rupture",
                "Import CSV",
                "Evaluation modeles",
            ]
            if u["role"] == "admin":
                pages.append("Administration")
            choice = st.radio("Navigation", pages, label_visibility="collapsed")
            st.divider()
            if st.button("Se deconnecter", use_container_width=True):
                st.session_state.token = None
                st.session_state.user = None
                st.session_state.last_forecast = None
                st.rerun()
            st.caption(f"Backend : `{API_BASE_URL}`")
            return choice

        return "Connexion"


def page_login() -> None:
    st.markdown("## Plateforme de prevision des ventes commerciales")
    st.markdown(
        "<div class='pv-banner'>"
        "Prototype academique utilisant des donnees <strong>100 % synthetiques</strong>. "
        "L'authentification s'effectue via jeton JWT stocke en session."
        "</div>",
        unsafe_allow_html=True,
    )

    tab_login, tab_reg = st.tabs(["Connexion", "Creer un compte"])
    with tab_login:
        with st.form("login_form"):
            username = st.text_input("Nom d'utilisateur", placeholder="ex. commercial")
            password = st.text_input("Mot de passe", type="password")
            submitted = st.form_submit_button("Se connecter", type="primary", use_container_width=True)
        if submitted:
            try:
                data = get_client().login(username.strip(), password)
                st.session_state.token = data["access_token"]
                st.session_state.user = data["user"]
                st.rerun()
            except ApiError as exc:
                show_api_error(exc)

    with tab_reg:
        with st.form("register_form"):
            r_user = st.text_input("Identifiant", placeholder="ex. analyste_1")
            r_email = st.text_input("Adresse e-mail", placeholder="ex. analyste@exemple.local")
            r_pwd = st.text_input("Mot de passe (8 caracteres min.)", type="password")
            r_role = st.selectbox("Role demande", ["commercial", "stock"])
            r_sub = st.form_submit_button("Creer le compte", use_container_width=True)
        if r_sub:
            try:
                get_client().register(r_user.strip(), r_email.strip(), r_pwd, r_role)
                st.success("Compte cree. Vous pouvez maintenant vous connecter.")
            except ApiError as exc:
                show_api_error(exc)


def page_dashboard() -> None:
    st.markdown("## Tableau de bord commercial")
    client = get_client()
    try:
        stores = [s["nom"] for s in client.stores()]
        products = client.products()
    except ApiError as exc:
        show_api_error(exc)
        return

    categories = sorted({p["categorie"] for p in products})
    c1, c2, c3 = st.columns([2, 2, 2])
    sel_store = c1.selectbox("Magasin", ["Tous"] + stores)
    sel_cat = c2.selectbox("Categorie", ["Toutes"] + categories)
    period_choice = c3.selectbox("Periode", ["Tout l'historique", "12 derniers mois", "6 derniers mois"])

    date_debut = None
    if period_choice == "12 derniers mois":
        date_debut = "2025-12-01"
    elif period_choice == "6 derniers mois":
        date_debut = "2026-06-01"

    try:
        report = client.sales_report(date_debut=date_debut, magasin=sel_store, categorie=sel_cat)
    except ApiError as exc:
        show_api_error(exc)
        return

    kpis = report["kpis"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Chiffre d'affaires", f"{kpis['total_ca_mad']:,.0f} MAD".replace(",", " "))
    m2.metric("Unites vendues", f"{kpis['total_quantite']:,}".replace(",", " "))
    m3.metric("Prix moyen pondere", f"{kpis.get('prix_moyen_pondere_mad', 0):.2f} MAD")
    m4.metric("Lignes analysees", f"{kpis['total_lignes']:,}".replace(",", " "))

    if kpis["total_lignes"] == 0:
        st.info("Aucune vente ne correspond aux filtres selectionnes.")
        return

    st.write("")
    months_df = pd.DataFrame(report["par_mois"])
    fig_m = go.Figure()
    fig_m.add_trace(
        go.Scatter(
            x=months_df["mois"],
            y=months_df["ca_mad"],
            mode="lines+markers",
            name="CA mensuel (MAD)",
            line=dict(color="#E03E1A", width=2.5),
            marker=dict(size=6),
            fill="tozeroy",
            fillcolor="rgba(224,62,26,0.08)",
        )
    )
    st.plotly_chart(layout_chart(fig_m, "Evolution mensuelle du chiffre d'affaires", "MAD"), use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        store_df = pd.DataFrame(report["par_magasin"])
        fig_s = go.Figure(
            go.Bar(
                x=store_df["magasin"],
                y=store_df["ca_mad"],
                marker_color="#141413",
                text=[f"{v/1e6:.2f} M" for v in store_df["ca_mad"]],
                textposition="outside",
            )
        )
        st.plotly_chart(layout_chart(fig_s, "Repartition du CA par magasin", "MAD"), use_container_width=True)

    with col_b:
        cat_df = pd.DataFrame(report["par_categorie"])
        fig_c = go.Figure(
            go.Bar(
                x=cat_df["categorie"],
                y=cat_df["quantite"],
                marker_color="#E03E1A",
                text=[f"{v:,}".replace(",", " ") for v in cat_df["quantite"]],
                textposition="outside",
            )
        )
        st.plotly_chart(layout_chart(fig_c, "Volumes vendus par categorie", "Unites"), use_container_width=True)

    st.markdown("#### Performance par produit")
    prod_df = pd.DataFrame(report["par_produit"])
    prod_df = prod_df.rename(
        columns={
            "code": "Code",
            "nom": "Produit",
            "categorie": "Categorie",
            "quantite": "Unites",
            "ca_mad": "CA (MAD)",
        }
    )
    st.dataframe(prod_df, use_container_width=True, hide_index=True)


def page_forecasts() -> None:
    st.markdown("## Previsions & comparaison de scenarios")
    client = get_client()
    try:
        products = client.products()
        stores = [s["nom"] for s in client.stores()]
    except ApiError as exc:
        show_api_error(exc)
        return

    if not products or not stores:
        st.warning("Importez d'abord des donnees de ventes.")
        return

    prod_labels = {f"{p['code']} | {p['nom']}": p["code"] for p in products}
    with st.form("forecast_form"):
        c1, c2, c3, c4 = st.columns([2.4, 1.6, 1.2, 1.3])
        sel_prod_label = c1.selectbox("Produit", list(prod_labels.keys()))
        sel_store = c2.selectbox("Magasin", stores)
        horizon = c3.selectbox("Horizon (jours)", [7, 14, 30, 60, 90], index=2)
        scenario = c4.selectbox("Scenario", ["central", "conservateur", "optimiste"], index=0)

        d1, d2 = st.columns([2, 2])
        promo_mult = d1.slider("Facteur d'ajustement demande", 0.70, 1.50, 1.00, 0.05)
        planned_promo = d2.checkbox("Simuler une promotion active (-10 % prix moyen)", value=False)
        submit = st.form_submit_button("Calculer la prevision", type="primary", use_container_width=True)

    product_code = prod_labels[sel_prod_label]
    if submit:
        try:
            res = client.create_forecast(
                product_code=product_code,
                store_name=sel_store,
                horizon_days=int(horizon),
                scenario=scenario,
                promo_multiplier=float(promo_mult),
                planned_promo=planned_promo,
            )
            st.session_state.last_forecast = res
            st.session_state.last_scenarios = client.compare_scenarios(
                product_code=product_code,
                store_name=sel_store,
                horizons=[7, 14, 30],
                planned_promo=planned_promo,
            )
        except ApiError as exc:
            show_api_error(exc)
            return

    fc = st.session_state.last_forecast
    if fc:
        for w in fc.get("warnings", []):
            st.markdown(f"<div class='pv-banner'>{w}</div>", unsafe_allow_html=True)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Demande prevue", f"{fc['predicted_total_qty']:,.0f} u.".replace(",", " "))
        k2.metric("CA estime", f"{fc['predicted_total_revenue_mad']:,.0f} MAD".replace(",", " "))
        k3.metric("Moyenne / jour", f"{fc['avg_daily_qty']:.1f} u.")
        k4.metric("Modele actif", fc["model_label"].replace(" Regressor", "").replace("HistGradientBoosting", "HistGB"))

        hist_df = pd.DataFrame(fc["recent_history"])
        pts_df = pd.DataFrame(fc["points"])

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=hist_df["date"],
                y=hist_df["quantite"],
                mode="lines",
                name="Historique (60j)",
                line=dict(color="#141413", width=1.8),
            )
        )
        # 95% empirical band
        fig.add_trace(
            go.Scatter(
                x=list(pts_df["date"]) + list(pts_df["date"])[::-1],
                y=list(pts_df["upper_95"]) + list(pts_df["lower_95"])[::-1],
                fill="toself",
                fillcolor="rgba(224,62,26,0.10)",
                line=dict(color="rgba(0,0,0,0)"),
                name="Intervalle empirique 95 %",
                hoverinfo="skip",
            )
        )
        # 80% empirical band
        fig.add_trace(
            go.Scatter(
                x=list(pts_df["date"]) + list(pts_df["date"])[::-1],
                y=list(pts_df["upper_80"]) + list(pts_df["lower_80"])[::-1],
                fill="toself",
                fillcolor="rgba(224,62,26,0.22)",
                line=dict(color="rgba(0,0,0,0)"),
                name="Intervalle empirique 80 %",
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=pts_df["date"],
                y=pts_df["quantite_prevue"],
                mode="lines+markers",
                name=f"Prevision ({fc['scenario']})",
                line=dict(color="#E03E1A", width=2.5),
                marker=dict(size=5),
            )
        )
        st.plotly_chart(
            layout_chart(
                fig,
                f"{fc['product_code']} | {fc['store_name']} (horizon {fc['horizon_days']} jours)",
                "Unites / jour",
            ),
            use_container_width=True,
        )

        # Export CSV
        try:
            csv_bytes = client.export_forecast_csv(fc["id"])
            st.download_button(
                "Exporter la prevision (CSV)",
                data=csv_bytes,
                file_name=f"prevision_{fc['product_code']}_{fc['store_name']}_{fc['horizon_days']}j.csv",
                mime="text/csv",
            )
        except ApiError as exc:
            show_api_error(exc)

        scen_data = st.session_state.get("last_scenarios")
        if scen_data:
            st.markdown("#### Comparaison des scenarios (7, 14 et 30 jours)")
            comp_df = pd.DataFrame(scen_data["comparaison"]).rename(
                columns={
                    "horizon_jours": "Horizon (j)",
                    "conservateur_quantite": "Conservateur (-10%) u.",
                    "conservateur_ca_mad": "Conservateur CA (MAD)",
                    "central_quantite": "Central u.",
                    "central_ca_mad": "Central CA (MAD)",
                    "optimiste_quantite": "Optimiste (+12%) u.",
                    "optimiste_ca_mad": "Optimiste CA (MAD)",
                }
            )
            st.dataframe(comp_df, use_container_width=True, hide_index=True)

    st.markdown("#### Historique des previsions enregistrees")
    try:
        hist_list = client.list_forecasts(limit=12)
        if hist_list:
            st.dataframe(pd.DataFrame(hist_list), use_container_width=True, hide_index=True)
    except ApiError as exc:
        show_api_error(exc)


def page_alerts() -> None:
    st.markdown("## Alertes de risque de rupture de stock")
    st.markdown(
        "<div class='pv-banner'>"
        "<strong>Extension metier :</strong> croisement de la demande prevue avec l'instantane "
        "de stock fictif afin d'anticiper les reapprovisionnements selon le delai fournisseur."
        "</div>",
        unsafe_allow_html=True,
    )
    client = get_client()
    try:
        stores = [s["nom"] for s in client.stores()]
    except ApiError as exc:
        show_api_error(exc)
        return

    c1, c2, c3 = st.columns(3)
    horizon = c1.selectbox("Horizon d'analyse (jours)", [14, 30, 60], index=1)
    safety = c2.slider("Facteur de securite", 1.0, 1.8, 1.2, 0.05)
    store = c3.selectbox("Magasin", ["Tous"] + stores)

    try:
        data = client.stockout_alerts(horizon_days=horizon, safety_factor=safety, store_name=store)
    except ApiError as exc:
        show_api_error(exc)
        return

    s = data["summary"]
    k1, k2, k3 = st.columns(3)
    k1.metric("Risque critique", s["critique"])
    k2.metric("A surveiller", s["attention"])
    k3.metric("Stock suffisant", s["ok"])

    alerts = data["alerts"]
    if not alerts:
        st.info("Aucun stock enregistre. Importez un instantane dans l'onglet Import CSV.")
        return

    df = pd.DataFrame(alerts)
    color_map = {"critique": "#E03E1A", "attention": "#B45309", "ok": "#1F7A4A"}
    fig = go.Figure(
        go.Bar(
            x=[f"{r['product_code']} ({r['store_name'].replace('Magasin-', '')})" for r in alerts],
            y=df["couverture_jours"],
            marker_color=[color_map.get(lvl, "#475569") for lvl in df["niveau_risque"]],
            text=[f"{v:.1f} j" for v in df["couverture_jours"]],
            textposition="outside",
        )
    )
    st.plotly_chart(layout_chart(fig, "Jours de couverture estimes par couple produit / magasin", "Jours"), use_container_width=True)

    display_df = df[
        [
            "niveau_risque",
            "product_code",
            "product_name",
            "store_name",
            "stock_actuel",
            "delai_reappro_jours",
            "demande_prevue_horizon",
            "couverture_jours",
            "date_rupture_estimee",
            "commande_recommandee",
        ]
    ].rename(
        columns={
            "niveau_risque": "Niveau",
            "product_code": "Code",
            "product_name": "Produit",
            "store_name": "Magasin",
            "stock_actuel": "Stock",
            "delai_reappro_jours": "Delai (j)",
            "demande_prevue_horizon": f"Demande {horizon}j",
            "couverture_jours": "Couverture (j)",
            "date_rupture_estimee": "Rupture estimee",
            "commande_recommandee": "Commande sugg.",
        }
    )
    st.dataframe(display_df, use_container_width=True, hide_index=True)


def page_import() -> None:
    st.markdown("## Import & validation des donnees CSV")
    role = st.session_state.user["role"]
    client = get_client()

    t1, t2 = st.tabs(["Historique des ventes", "Instantane des stocks"])
    with t1:
        if role not in ("admin", "commercial"):
            st.info("Seuls les roles `commercial` et `admin` peuvent importer des ventes.")
        else:
            st.caption("Colonnes obligatoires : `date`, `produit`, `quantite`, `prix`. Optionnelles : `nom_produit`, `categorie`, `magasin`, `promotion`.")
            up = st.file_uploader("Choisir un fichier CSV de ventes", type=["csv"])
            if up is not None:
                raw = up.getvalue()
                try:
                    preview_df = pd.read_csv(io.BytesIO(raw))
                    st.markdown("##### Apercu local avant envoi")
                    st.dataframe(preview_df.head(10), use_container_width=True, hide_index=True)
                except Exception as exc:
                    st.warning(f"Apercu local impossible : {exc}")

                if st.button("Valider et importer via l'API", type="primary"):
                    try:
                        resp = client.import_sales_csv(up.name, raw)
                        d = resp["data"]
                        st.success(resp["message"])
                        c1, c2, c3, c4 = st.columns(4)
                        c1.metric("Total lignes", d["rows_total"])
                        c2.metric("Inserees", d["rows_inserted"])
                        c3.metric("Doublons ignores", d["rows_duplicates"])
                        c4.metric("Rejetees", d["rows_rejected"])
                        if d.get("errors_sample"):
                            st.warning("Anomalies detectees et ignorees :")
                            st.json(d["errors_sample"])
                    except ApiError as exc:
                        show_api_error(exc)

    with t2:
        if role not in ("admin", "stock"):
            st.info("Seuls les roles `stock` et `admin` peuvent mettre a jour les stocks.")
        else:
            up_s = st.file_uploader("Choisir un fichier CSV de stocks", type=["csv"], key="stock_up")
            if up_s is not None and st.button("Importer instantane stock", type="primary"):
                try:
                    resp = client.import_stocks_csv(up_s.name, up_s.getvalue())
                    st.success(f"{resp['data']['stocks_updated']} couple(s) produit/magasin mis a jour.")
                except ApiError as exc:
                    show_api_error(exc)

    st.markdown("#### Historique des lots d'import")
    try:
        batches = client.import_history()
        if batches:
            bdf = pd.DataFrame(batches)[
                ["id", "filename", "uploaded_by", "status", "rows_total", "rows_inserted", "rows_duplicates", "rows_rejected", "created_at"]
            ]
            st.dataframe(bdf, use_container_width=True, hide_index=True)
    except ApiError as exc:
        show_api_error(exc)


def page_evaluation() -> None:
    st.markdown("## Evaluation chronologique des modeles")
    client = get_client()

    if st.session_state.user["role"] == "admin":
        if st.button("Relancer l'entrainement et la comparaison", type="primary"):
            with st.spinner("Entrainement sur decoupage chronologique..."):
                try:
                    client.retrain_models()
                    st.success("Modeles reentraines et evaluation mise a jour.")
                except ApiError as exc:
                    show_api_error(exc)

    try:
        ev = client.evaluation()
    except ApiError as exc:
        show_api_error(exc)
        return

    sp = ev["split"]
    st.markdown(
        f"<div class='pv-banner'>"
        f"<strong>Decoupage strict sans fuite de donnees :</strong> "
        f"Entrainement <code>{sp['train_start']}</code> au <code>{sp['train_end']}</code> ({sp['train_rows']:,} lignes) "
        f"| Test <code>{sp['test_start']}</code> au <code>{sp['test_end']}</code> ({sp['test_rows']:,} lignes). "
        f"Modele retenu : <strong>{ev['best_model_label']}</strong>."
        f"</div>".replace(",", " "),
        unsafe_allow_html=True,
    )

    rows = []
    for m in ev["models"]:
        rows.append(
            {
                "Modele": m["label"],
                "Type": "Baseline" if m.get("is_baseline") else "ML",
                "MAE": m["metrics"]["mae"],
                "RMSE": m["metrics"]["rmse"],
                "WAPE (%)": m["metrics"]["wape"],
                "R2": m["metrics"]["r2"],
                "Retenu": "Oui" if m["model_name"] == ev["best_model"] else "Non",
            }
        )
    mdf = pd.DataFrame(rows)
    st.dataframe(mdf, use_container_width=True, hide_index=True)

    col_a, col_b = st.columns(2)
    with col_a:
        fig_r = go.Figure()
        fig_r.add_trace(go.Bar(x=mdf["Modele"], y=mdf["RMSE"], name="RMSE", marker_color="#E03E1A"))
        fig_r.add_trace(go.Bar(x=mdf["Modele"], y=mdf["MAE"], name="MAE", marker_color="#141413"))
        fig_r.update_layout(barmode="group")
        st.plotly_chart(layout_chart(fig_r, "MAE / RMSE (test 90j)", "Unites"), use_container_width=True)

    with col_b:
        best_obj = next((m for m in ev["models"] if m["model_name"] == ev["best_model"]), ev["models"][0])
        if best_obj.get("test_series_total"):
            tdf = pd.DataFrame(best_obj["test_series_total"])
            fig_t = go.Figure()
            fig_t.add_trace(go.Scatter(x=tdf["date"], y=tdf["reel"], name="Reel", line=dict(color="#141413", width=1.8)))
            fig_t.add_trace(go.Scatter(x=tdf["date"], y=tdf["predit"], name="Predit", line=dict(color="#E03E1A", width=1.8, dash="dash")))
            st.plotly_chart(layout_chart(fig_t, "Ventes totales reelles vs predites (test)", "Unites / jour"), use_container_width=True)

    if best_obj.get("per_product"):
        pp_rows = [{"Produit": k, **v} for k, v in best_obj["per_product"].items()]
        st.markdown("#### Detail des erreurs par produit (modele retenu)")
        st.dataframe(pd.DataFrame(pp_rows), use_container_width=True, hide_index=True)


def page_admin() -> None:
    st.markdown("## Administration & journal d'audit")
    client = get_client()
    t1, t2 = st.tabs(["Utilisateurs & roles", "Journal d'audit"])
    with t1:
        try:
            users = client.admin_users()
            st.dataframe(pd.DataFrame(users), use_container_width=True, hide_index=True)
        except ApiError as exc:
            show_api_error(exc)
    with t2:
        try:
            logs = client.admin_audit(limit=100)
            st.caption("Aucun mot de passe, jeton JWT ou cle API n'est enregistre dans ce journal.")
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
        except ApiError as exc:
            show_api_error(exc)


selected = render_sidebar()
if selected == "Connexion":
    page_login()
elif selected == "Tableau de bord":
    page_dashboard()
elif selected == "Previsions & scenarios":
    page_forecasts()
elif selected == "Alertes de rupture":
    page_alerts()
elif selected == "Import CSV":
    page_import()
elif selected == "Evaluation modeles":
    page_evaluation()
elif selected == "Administration":
    page_admin()
