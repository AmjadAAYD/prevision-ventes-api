"""Generate technical charts, editable DOCX report, and publication-ready PDF report for Mini-Projet 04."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CHARTS = DOCS / "charts"
SHOTS = DOCS / "screenshots"
ASSETS = DOCS / "assets"
CHARTS.mkdir(parents=True, exist_ok=True)
ASSETS.mkdir(parents=True, exist_ok=True)

# Copy EMSI logo if available locally from slides hub
EMSI_SRC = Path(r"C:\Users\amjad\.gemini\antigravity\scratch\voltgeist-slides\public\emsi-logo.png")
EMSI_LOGO = ASSETS / "emsi-logo.png"
if EMSI_SRC.exists() and not EMSI_LOGO.exists():
    shutil.copy2(EMSI_SRC, EMSI_LOGO)

# Swiss Editorial Palette (zero neon, zero em dashes)
INK = "#141413"
PAPER = "#F5F3EE"
MUTED = "#55524C"
SIGNAL = "#E03E1A"
OK = "#1F7A4A"
AMBER = "#B45309"
SLATE = "#3B4048"
GRID = "#DCD8CE"


def style_ax(ax, title: str, xlabel: str = "", ylabel: str = "") -> None:
    ax.set_facecolor("#FFFFFF")
    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(INK)
    ax.spines["bottom"].set_color(INK)
    ax.tick_params(colors=INK, labelsize=8.5)
    ax.set_title(title, fontsize=11, fontweight="bold", color=INK, loc="left", pad=10)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9, color=MUTED)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9, color=MUTED)


def make_charts(eval_data: dict, bench_data: dict, snap_data: dict) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    plt.rcParams["font.family"] = "DejaVu Sans"

    # 1. Model comparison MAE vs RMSE
    models = eval_data["models"]
    labels = [m["label"].replace(" Regressor", "").replace("Regression ", "") for m in models]
    mae = [m["metrics"]["mae"] for m in models]
    rmse = [m["metrics"]["rmse"] for m in models]
    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8.2, 3.6), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    b1 = ax.bar(x - w / 2, rmse, w, label="RMSE (unites)", color=SIGNAL, zorder=3)
    b2 = ax.bar(x + w / 2, mae, w, label="MAE (unites)", color=INK, zorder=3)
    for bar in b1:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.25, f"{bar.get_height():.2f}", ha="center", fontsize=7.5, color=INK, fontweight="bold")
    for bar in b2:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.25, f"{bar.get_height():.2f}", ha="center", fontsize=7.5, color=MUTED)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, max(rmse) * 1.18)
    style_ax(ax, "Comparaison des erreurs sur le jeu de test chronologique (90 jours)", ylabel="Erreur (unites / jour)")
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8.5)
    fig.tight_layout()
    p = CHARTS / "chart_models_compare.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["models_compare"] = p

    # 2. Actual vs Predicted (best model, total daily sales on 90-day test window)
    best = next(m for m in models if m["model_name"] == eval_data["best_model"])
    ts = best["test_series_total"]
    dates = np.arange(len(ts))
    tick_idx = np.linspace(0, len(ts) - 1, 7, dtype=int)
    reel = [r["reel"] for r in ts]
    pred = [r["predit"] for r in ts]
    fig, ax = plt.subplots(figsize=(8.2, 3.3), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.plot(dates, reel, color=INK, linewidth=1.6, label="Ventes reelles (total 18 series)")
    ax.plot(dates, pred, color=SIGNAL, linewidth=1.6, linestyle="--", label=f"Predit ({best['label']})")
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([ts[i]["date"][5:] for i in tick_idx], fontsize=8)
    style_ax(ax, "Ventes journalieres reelles vs predites (fenetre de test 2026-09-02 a 2026-11-30)", xlabel="Date (MM-JJ)", ylabel="Unites / jour")
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8.5)
    fig.tight_layout()
    p = CHARTS / "chart_actual_vs_pred.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["actual_vs_pred"] = p

    # 3. Sample 30-day forecast with 80% / 95% empirical intervals (PRD-001 Magasin-Centre)
    fc = snap_data["sample_forecast_prd001"]
    hist = fc["recent_history"][-35:]
    pts = fc["points"]
    hx = np.arange(len(hist))
    fx = np.arange(len(hist), len(hist) + len(pts))
    all_dates = [r["date"][5:] for r in hist] + [r["date"][5:] for r in pts]
    fig, ax = plt.subplots(figsize=(8.2, 3.4), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.plot(hx, [r["quantite"] for r in hist], color=INK, linewidth=1.6, label="Historique recent (35j)")
    ax.fill_between(fx, [r["lower_95"] for r in pts], [r["upper_95"] for r in pts], color=SIGNAL, alpha=0.12, label="Intervalle empirique 95 %")
    ax.fill_between(fx, [r["lower_80"] for r in pts], [r["upper_80"] for r in pts], color=SIGNAL, alpha=0.26, label="Intervalle empirique 80 %")
    ax.plot(fx, [r["quantite_prevue"] for r in pts], color=SIGNAL, linewidth=2.0, label="Prevision centrale (30j)")
    ax.axvline(len(hist) - 0.5, color=MUTED, linestyle=":", linewidth=1.0)
    ticks = np.linspace(0, len(all_dates) - 1, 8, dtype=int)
    ax.set_xticks(ticks)
    ax.set_xticklabels([all_dates[i] for i in ticks], fontsize=8)
    style_ax(ax, "Prevision PRD-001 / Magasin-Centre (horizon 30 jours, bandes empiriques)", xlabel="Date (MM-JJ)", ylabel="Unites / jour")
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    p = CHARTS / "chart_forecast_30d.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["forecast_30d"] = p

    # 4. Latency benchmark chart (mean vs p95, horizontal bars, log-safe visual)
    items = list(bench_data.items())
    short_names = [k.replace("POST /api/v1/", "POST /").replace("GET /api/v1/", "GET /") for k, _ in items]
    means = [v["mean_ms"] for _, v in items]
    p95s = [v["p95_ms"] for _, v in items]
    y = np.arange(len(short_names))
    fig, ax = plt.subplots(figsize=(8.2, 3.4), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.barh(y + 0.18, p95s, height=0.35, color=SIGNAL, label="p95 (ms)", zorder=3)
    ax.barh(y - 0.18, means, height=0.35, color=INK, label="Moyenne (ms)", zorder=3)
    for idx, (mn, p95) in enumerate(zip(means, p95s)):
        ax.text(p95 + 80, idx + 0.18, f"{p95:.1f} ms", va="center", fontsize=7.3, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels(short_names, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, max(p95s) * 1.25)
    style_ax(ax, "Temps de reponse de l'API (moyenne et percentile 95)", xlabel="Latence (ms)")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, loc="upper right", ncol=2, fontsize=8.5)
    fig.tight_layout()
    p = CHARTS / "chart_latency.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["latency"] = p

    # 5. Monthly revenue curve from real sales report
    months = snap_data["sales_report"]["par_mois"]
    fig, ax = plt.subplots(figsize=(8.2, 3.0), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    mx = np.arange(len(months))
    ca_k = [r["ca_mad"] / 1000.0 for r in months]
    ax.fill_between(mx, 0, ca_k, color=SIGNAL, alpha=0.12)
    ax.plot(mx, ca_k, color=SIGNAL, marker="o", markersize=4, linewidth=1.8, label="CA mensuel (kMAD)")
    tick_m = np.arange(0, len(months), 3)
    ax.set_xticks(tick_m)
    ax.set_xticklabels([months[i]["mois"] for i in tick_m], fontsize=8)
    style_ax(ax, "Evolution mensuelle du chiffre d'affaires synthetique (24 mois)", ylabel="kMAD")
    ax.legend(frameon=False, loc="upper left", fontsize=8.5)
    fig.tight_layout()
    p = CHARTS / "chart_monthly_ca.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["monthly_ca"] = p

    # 6. Stockout coverage chart
    alerts = snap_data["stock_alerts"]["alerts"]
    fig, ax = plt.subplots(figsize=(8.2, 3.2), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax_labels = [f"{a['product_code']}-{a['store_name'].replace('Magasin-','')[0]}" for a in alerts]
    cov = [a["couverture_jours"] for a in alerts]
    cmap = {"critique": SIGNAL, "attention": AMBER, "ok": OK}
    bar_cols = [cmap[a["niveau_risque"]] for a in alerts]
    ax.bar(np.arange(len(alerts)), cov, color=bar_cols, zorder=3)
    ax.axhline(7, color=SIGNAL, linestyle="--", linewidth=0.9, label="Seuil critique (delai + 2j)")
    ax.axhline(15, color=AMBER, linestyle=":", linewidth=0.9, label="Seuil surveillance")
    ax.set_xticks(np.arange(len(alerts)))
    ax.set_xticklabels(ax_labels, rotation=45, ha="right", fontsize=7.5)
    style_ax(ax, "Couverture de stock estimee sur les 18 couples produit / magasin", ylabel="Jours de stock")
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    p = CHARTS / "chart_stock_alerts.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["stock_alerts"] = p

    return paths


def fmt_fr(n: float, decimals: int = 2) -> str:
    s = f"{n:,.{decimals}f}".replace(",", " ").replace(".", ",")
    return s


def build_pdf(eval_data: dict, bench_data: dict, snap_data: dict, charts: dict[str, Path], out_pdf: Path) -> None:
    def on_page(canvas, doc):
        canvas.saveState()
        w, h = A4
        if doc.page > 1:
            canvas.setStrokeColor(colors.HexColor(GRID))
            canvas.setLineWidth(0.7)
            canvas.line(1.8 * cm, h - 1.35 * cm, w - 1.8 * cm, h - 1.35 * cm)
            canvas.setFont("Helvetica-Bold", 7.5)
            canvas.setFillColor(colors.HexColor(INK))
            canvas.drawString(1.8 * cm, h - 1.15 * cm, "PREVVENTES API  |  MINI-PROJET 04")
            canvas.setFont("Helvetica", 7.5)
            canvas.setFillColor(colors.HexColor(MUTED))
            canvas.drawRightString(w - 1.8 * cm, h - 1.15 * cm, "5IIR - IADATA1  |  EMSI Rabat")
            canvas.line(1.8 * cm, 1.3 * cm, w - 1.8 * cm, 1.3 * cm)
            canvas.drawString(1.8 * cm, 0.9 * cm, "Amjad AAYD  |  Encadre par Pr. Yassine Rhazali")
            canvas.setFont("Helvetica-Bold", 7.5)
            canvas.drawRightString(w - 1.8 * cm, 0.9 * cm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Rapport Technique - Mini-Projet 04 - PrevVentes API",
        author="Amjad AAYD",
    )

    styles = getSampleStyleSheet()
    s_kicker = ParagraphStyle("kicker", fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.HexColor(SIGNAL), spaceAfter=6)
    s_title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=24, leading=28, textColor=colors.HexColor(INK), spaceAfter=10)
    s_sub = ParagraphStyle("sub", fontName="Helvetica", fontSize=11.5, leading=16, textColor=colors.HexColor(MUTED), spaceAfter=18)
    s_h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=colors.HexColor(INK), spaceBefore=12, spaceAfter=6)
    s_h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=colors.HexColor(SIGNAL), spaceBefore=9, spaceAfter=4)
    s_body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.3, leading=13.5, textColor=colors.HexColor(INK), alignment=TA_JUSTIFY, spaceAfter=6)
    s_cap = ParagraphStyle("cap", fontName="Helvetica-Oblique", fontSize=7.8, leading=10, textColor=colors.HexColor(MUTED), alignment=TA_CENTER, spaceBefore=3, spaceAfter=8)
    s_cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=8.0, leading=10.5, textColor=colors.HexColor(INK))
    s_cell_b = ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.0, leading=10.5, textColor=colors.white)

    story = []

    # Cover Page
    if EMSI_LOGO.exists():
        story.append(RLImage(str(EMSI_LOGO), width=6.0 * cm, height=2.1 * cm, kind="proportional"))
        story.append(Spacer(1, 1.2 * cm))
    story.append(Paragraph("DEVELOPPEMENT D'APPLICATIONS INTELLIGENTES  |  5IIR - IADATA1", s_kicker))
    story.append(Paragraph("API intelligente de prevision<br/>des ventes commerciales", s_title))
    story.append(Paragraph("Rapport technique du Mini-Projet 04 : architecture REST FastAPI, validation CSV stricte, modelisation chronologique scikit-learn, interface Streamlit et alertes de rupture de stock.", s_sub))
    story.append(Spacer(1, 0.8 * cm))

    meta_tbl = Table(
        [
            [Paragraph("Champ", s_cell_b), Paragraph("Information", s_cell_b)],
            [Paragraph("Realise par", s_cell), Paragraph("Amjad AAYD", s_cell)],
            [Paragraph("Encadrant", s_cell), Paragraph("Pr. Yassine Rhazali", s_cell)],
            [Paragraph("Etablissement", s_cell), Paragraph("EMSI Rabat (5IIR - IADATA1)", s_cell)],
            [Paragraph("Annee universitaire", s_cell), Paragraph("2026-2027", s_cell)],
            [Paragraph("Date de presentation", s_cell), Paragraph("23 decembre 2026", s_cell)],
            [Paragraph("Depot public GitHub", s_cell), Paragraph("https://github.com/AmjadAAYD/prevision-ventes-api", s_cell)],
            [Paragraph("Contact remise", s_cell), Paragraph("rhazali.formations@gmail.com", s_cell)],
        ],
        colWidths=[5.5 * cm, 11.7 * cm],
    )
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FFFFFF"), colors.HexColor(PAPER)]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 1.4 * cm))

    kpis = snap_data["sales_report"]["kpis"]
    kpi_style_num = ParagraphStyle("knum", fontName="Helvetica-Bold", alignment=TA_CENTER, fontSize=14, leading=18, textColor=colors.HexColor(INK), spaceAfter=4)
    kpi_style_sig = ParagraphStyle("ksig", fontName="Helvetica-Bold", alignment=TA_CENTER, fontSize=14, leading=18, textColor=colors.HexColor(SIGNAL), spaceAfter=4)
    kpi_style_ok = ParagraphStyle("kok", fontName="Helvetica-Bold", alignment=TA_CENTER, fontSize=14, leading=18, textColor=colors.HexColor(OK), spaceAfter=4)
    kpi_style_lbl = ParagraphStyle("klbl", fontName="Helvetica", alignment=TA_CENTER, fontSize=6.8, leading=9, textColor=colors.HexColor(MUTED))
    kpi_tbl = Table(
        [
            [
                [Paragraph("13 140", kpi_style_num), Paragraph("LIGNES SYNTHETIQUES<br/>24 MOIS", kpi_style_lbl)],
                [Paragraph("28,51 M MAD", kpi_style_sig), Paragraph("CHIFFRE D'AFFAIRES<br/>SIMULE", kpi_style_lbl)],
                [Paragraph("R2 = 0,9199", kpi_style_ok), Paragraph("HISTGRADIENTBOOSTING<br/>TEST 90 JOURS", kpi_style_lbl)],
                [Paragraph("22 / 22", kpi_style_num), Paragraph("TESTS PYTEST<br/>REUSSIS", kpi_style_lbl)],
            ]
        ],
        colWidths=[4.3 * cm] * 4,
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(PAPER)),
        ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor(INK)),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 13),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 13),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 1.2 * cm))
    story.append(Paragraph("Note de confidentialite : toutes les donnees de ventes et de stocks utilisees dans ce projet sont 100 % synthetiques (aucune donnee personnelle, commerciale ou financiere reelle). Les previsions et intervalles empiriques restent indicatifs.", s_cap))
    story.append(PageBreak())

    # Section 1: Contexte & Architecture
    story.append(Paragraph("1. Contexte, objectifs et architecture logicielle", s_h1))
    story.append(Paragraph(
        "Dans un environnement commercial, l'absence de visibilite fiable sur la demande future provoque soit des ruptures de stock couteuses, soit un surstockage immobilisant la tresorerie. Le Mini-Projet 04 repond a ce besoin en exposant une chaine applicative complete allant de l'import CSV valide cote serveur jusqu'a la restitution visuelle dans une interface web interactive.",
        s_body,
    ))
    story.append(Paragraph(
        "L'architecture suit une separation stricte en cinq couches conformement a l'Annexe A.1 : (1) interface Streamlit + Plotly sur le port 8501, (2) API REST FastAPI sur le port 8000 avec enveloppe JSON uniforme (success, data, message ou error), (3) services metier (ingestion, prevision, reporting), (4) moteur IA scikit-learn avec artefacts joblib, et (5) persistance relationnelle SQLAlchemy 2.x sur SQLite (compatible PostgreSQL via DATABASE_URL).",
        s_body,
    ))
    story.append(Paragraph("1.1 Choix technologiques justifies", s_h2))
    tech_tbl = Table(
        [
            [Paragraph("Couche", s_cell_b), Paragraph("Technologie", s_cell_b), Paragraph("Justification", s_cell_b)],
            [Paragraph("Backend REST", s_cell), Paragraph("FastAPI + Uvicorn", s_cell), Paragraph("Validation Pydantic v2 native, contrat OpenAPI automatique (/docs), performances elevees.", s_cell)],
            [Paragraph("Securite", s_cell), Paragraph("Argon2 + JWT HS256 + SlowAPI", s_cell), Paragraph("Hachage resistant au brute-force, RBAC cote serveur (admin/commercial/stock), quotas anti-abus.", s_cell)],
            [Paragraph("Base de donnees", s_cell), Paragraph("SQLAlchemy 2.x + SQLite", s_cell), Paragraph("Zero infrastructure pour la demonstration locale, migration immediate vers PostgreSQL.", s_cell)],
            [Paragraph("Machine Learning", s_cell), Paragraph("pandas + scikit-learn", s_cell), Paragraph("Pipelines reproductibles comparant 2 baselines naives a 3 regresseurs tabulaires.", s_cell)],
            [Paragraph("Interface Web", s_cell), Paragraph("Streamlit + Plotly", s_cell), Paragraph("Parcours analytique interactif (import CSV avec apercu, bandes 80%/95%, export CSV).", s_cell)],
            [Paragraph("Qualite", s_cell), Paragraph("pytest + TestClient", s_cell), Paragraph("22 tests couvrant logique metier, causalite, validation, securite, RBAC, 429 et latence.", s_cell)],
        ],
        colWidths=[3.0 * cm, 4.4 * cm, 9.8 * cm],
    )
    tech_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PAPER)]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("PADDING", (0, 0), (-1, -1), 5.5),
    ]))
    story.append(tech_tbl)

    # Section 2: Donnees & validation
    story.append(Paragraph("2. Jeu de donnees synthetique et validation stricte", s_h1))
    story.append(Paragraph(
        f"Le jeu principal ventes_demo.csv est genere de maniere reproductible (graine 20261219) sur 730 jours consecutifs (du {kpis['date_min']} au {kpis['date_max']}). Il couvre 6 produits repartis dans 4 categories et 3 magasins fictifs (Magasin-Nord, Magasin-Centre, Magasin-Sud), soit {kpis['total_lignes']} enregistrements representant {fmt_fr(kpis['total_quantite'], 0)} unites et {fmt_fr(kpis['total_ca_mad'], 2)} MAD de chiffre d'affaires simule.",
        s_body,
    ))
    story.append(Paragraph(
        "Pour tester le pipeline defensif, deux jeux complementaires accompagnent le depot : ventes_invalide.csv (12 lignes contenant volontairement date impossible 2026-13-45, quantite negative, prix non numerique, code produit vide et doublon) ainsi que ventes_court.csv (10 jours pour declencher le garde-fou INSUFFICIENT_DATA).",
        s_body,
    ))
    story.append(RLImage(str(charts["monthly_ca"]), width=16.8 * cm, height=6.1 * cm, kind="proportional"))
    story.append(Paragraph("Figure 1 : Evolution mensuelle du chiffre d'affaires synthetique sur 24 mois (pics saisonniers et promotions).", s_cap))

    # Section 3: API Contract & Security
    story.append(PageBreak())
    story.append(Paragraph("3. Contrat d'API REST et securite applicative", s_h1))
    story.append(Paragraph(
        "Toutes les routes suivent une enveloppe JSON uniforme conforme a l'Annexe A.2. Les erreurs retournent systematiquement un code metier explicite (INVALID_FILE_TYPE, MISSING_COLUMNS, ALL_ROWS_REJECTED, INSUFFICIENT_DATA, INVALID_HORIZON, TOKEN_EXPIRED, FORBIDDEN, RATE_LIMIT_EXCEEDED) associe au statut HTTP adapte (200, 201, 400, 401, 403, 404, 409, 413, 422, 429, 500, 503).",
        s_body,
    ))
    api_rows = [
        [Paragraph("Methode", s_cell_b), Paragraph("Endpoint", s_cell_b), Paragraph("Roles", s_cell_b), Paragraph("Role fonctionnel", s_cell_b)],
        [Paragraph("GET", s_cell), Paragraph("/api/v1/health", s_cell), Paragraph("Public", s_cell), Paragraph("Etat API, SQLite, modele actif", s_cell)],
        [Paragraph("POST", s_cell), Paragraph("/api/v1/auth/login", s_cell), Paragraph("Public (20/min)", s_cell), Paragraph("Emission du JWT Bearer (Argon2)", s_cell)],
        [Paragraph("POST", s_cell), Paragraph("/api/v1/donnees/importer", s_cell), Paragraph("commercial, admin", s_cell), Paragraph("Validation stricte & import CSV", s_cell)],
        [Paragraph("GET", s_cell), Paragraph("/api/v1/produits", s_cell), Paragraph("Tous roles", s_cell), Paragraph("Catalogue et filtres categorie/magasin", s_cell)],
        [Paragraph("POST", s_cell), Paragraph("/api/v1/previsions", s_cell), Paragraph("Tous roles (30/min)", s_cell), Paragraph("Prevision recursive + bandes 80/95%", s_cell)],
        [Paragraph("POST", s_cell), Paragraph("/api/v1/previsions/scenarios", s_cell), Paragraph("Tous roles (30/min)", s_cell), Paragraph("Comparaison conservateur/central/optimiste", s_cell)],
        [Paragraph("GET", s_cell), Paragraph("/api/v1/previsions/{id}/export", s_cell), Paragraph("Tous roles", s_cell), Paragraph("Telechargement CSV de la prevision", s_cell)],
        [Paragraph("GET", s_cell), Paragraph("/api/v1/modeles/evaluation", s_cell), Paragraph("Tous roles", s_cell), Paragraph("Metriques MAE/RMSE/WAPE/R2", s_cell)],
        [Paragraph("POST", s_cell), Paragraph("/api/v1/modeles/entrainer", s_cell), Paragraph("admin (6/min)", s_cell), Paragraph("Reentrainement chronologique", s_cell)],
        [Paragraph("GET", s_cell), Paragraph("/api/v1/rapports/ventes", s_cell), Paragraph("Tous roles", s_cell), Paragraph("Agregats CA par mois/magasin/produit", s_cell)],
        [Paragraph("POST", s_cell), Paragraph("/api/v1/alertes/rupture", s_cell), Paragraph("Tous roles", s_cell), Paragraph("Extension : risque de rupture de stock", s_cell)],
        [Paragraph("GET", s_cell), Paragraph("/api/v1/admin/audit", s_cell), Paragraph("admin", s_cell), Paragraph("Journal d'audit sans secrets", s_cell)],
    ]
    api_tbl = Table(api_rows, colWidths=[1.9 * cm, 5.5 * cm, 3.3 * cm, 6.5 * cm])
    api_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PAPER)]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("PADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(api_tbl)
    story.append(Spacer(1, 0.25 * cm))
    story.append(Paragraph(
        "Aucun secret, mot de passe ou cle API n'est present dans le code source ni dans Git. Le script scripts/init_demo.py genere un fichier .env local ignore par Git contenant une cle JWT_SECRET_KEY aleatoire de 48 octets, une cle SERVICE_API_KEY et des mots de passe locaux. Le journal d'audit stocke l'utilisateur, le role, la route, le code HTTP et la latence, mais jamais les jetons ni les mots de passe.",
        s_body,
    ))
    story.append(PageBreak())

    # Section 4: Modelisation & evaluation
    sp = eval_data["split"]
    story.append(Paragraph("4. Demarche IA et evaluation chronologique", s_h1))
    story.append(Paragraph(
        f"Toutes les variables explicatives temporelles (lags J-1, J-7, J-14, J-28 et moyennes/ecarts-types mobiles 7, 14, 28 jours) sont strictement causales (decalage de 1 jour avant agregation). Le jeu de donnees est separe chronologiquement sans melange : entrainement du {sp['train_start']} au {sp['train_end']} ({sp['train_rows']} lignes) puis test hors echantillon du {sp['test_start']} au {sp['test_end']} ({sp['test_rows']} lignes, soit 90 jours).",
        s_body,
    ))
    m_rows = [[Paragraph("Modele", s_cell_b), Paragraph("Type", s_cell_b), Paragraph("MAE", s_cell_b), Paragraph("RMSE", s_cell_b), Paragraph("WAPE (%)", s_cell_b), Paragraph("R2", s_cell_b), Paragraph("Statut", s_cell_b)]]
    for m in eval_data["models"]:
        mt = m["metrics"]
        is_b = m["model_name"] == eval_data["best_model"]
        m_rows.append([
            Paragraph(m["label"], s_cell),
            Paragraph("Baseline" if m.get("is_baseline") else "ML", s_cell),
            Paragraph(fmt_fr(mt["mae"], 3), s_cell),
            Paragraph(fmt_fr(mt["rmse"], 3), s_cell),
            Paragraph(f"{fmt_fr(mt['wape'], 2)} %", s_cell),
            Paragraph(fmt_fr(mt["r2"], 4), s_cell),
            Paragraph("<b>Retenu</b>" if is_b else "-", s_cell),
        ])
    mtbl = Table(m_rows, colWidths=[5.4 * cm, 1.9 * cm, 1.8 * cm, 1.8 * cm, 2.2 * cm, 1.9 * cm, 2.2 * cm])
    mtbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PAPER)]),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#FCEAE5")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(mtbl)
    story.append(Spacer(1, 0.25 * cm))
    story.append(Paragraph(
        "Le modele HistGradientBoostingRegressor surclasse nettement les deux references : le RMSE passe de 13,349 (naive J-7) et 12,658 (moyenne mobile 7j) a 8,274 unites/jour, soit une reduction d'erreur de -38,0 % par rapport a la naive saisonniere. Les intervalles de prevision 80 % et 95 % sont construits empiriquement a partir des quantiles de residus sur le test chronologique, elargis progressivement avec l'horizon et bornes a zero.",
        s_body,
    ))
    story.append(RLImage(str(charts["models_compare"]), width=16.6 * cm, height=7.2 * cm, kind="proportional"))
    story.append(Paragraph("Figure 2 : Comparaison MAE et RMSE des 5 modeles evalues sur le decoupage chronologique de 90 jours.", s_cap))
    story.append(RLImage(str(charts["actual_vs_pred"]), width=16.6 * cm, height=6.6 * cm, kind="proportional"))
    story.append(Paragraph("Figure 3 : Adequation entre ventes reelles et predites sur la fenetre de test hors echantillon.", s_cap))
    story.append(PageBreak())

    # Section 5: Previsions, scenarios & extension rupture de stock
    story.append(Paragraph("5. Previsions, scenarios et extension alertes de rupture", s_h1))
    fc = snap_data["sample_forecast_prd001"]
    story.append(Paragraph(
        f"A titre d'exemple, sur le couple PRD-001 (Huile d'olive bio 1L) et Magasin-Centre, la prevision centrale a 30 jours atteint {fmt_fr(fc['predicted_total_qty'], 2)} unites pour un chiffre d'affaires estime de {fmt_fr(fc['predicted_total_revenue_mad'], 2)} MAD. Les scenarios conservateur (-10 %) et optimiste (+12 %) encadrent les decisions d'approvisionnement.",
        s_body,
    ))
    story.append(RLImage(str(charts["forecast_30d"]), width=16.6 * cm, height=6.8 * cm, kind="proportional"))
    story.append(Paragraph("Figure 4 : Prevision PRD-001 / Magasin-Centre sur 30 jours avec intervalles empiriques 80 % et 95 %.", s_cap))

    sc_rows = [[
        Paragraph("Horizon", s_cell_b),
        Paragraph("Conservateur (-10%)", s_cell_b),
        Paragraph("Central (u.)", s_cell_b),
        Paragraph("Optimiste (+12%)", s_cell_b),
        Paragraph("CA Central (MAD)", s_cell_b),
    ]]
    for row in snap_data["sample_scenarios_prd001"]["comparaison"]:
        sc_rows.append([
            Paragraph(f"{row['horizon_jours']} jours", s_cell),
            Paragraph(f"{fmt_fr(row['conservateur_quantite'], 1)} u.", s_cell),
            Paragraph(f"{fmt_fr(row['central_quantite'], 1)} u.", s_cell),
            Paragraph(f"{fmt_fr(row['optimiste_quantite'], 1)} u.", s_cell),
            Paragraph(f"{fmt_fr(row['central_ca_mad'], 2)}", s_cell),
        ])
    sctbl = Table(sc_rows, colWidths=[2.6 * cm, 3.6 * cm, 3.2 * cm, 3.6 * cm, 4.2 * cm])
    sctbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PAPER)]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(sctbl)
    story.append(Spacer(1, 0.35 * cm))

    al_sum = snap_data["stock_alerts"]["summary"]
    story.append(Paragraph("5.1 Extension : alertes de risque de rupture de stock", s_h2))
    story.append(Paragraph(
        f"En croisant la demande prevue a 30 jours avec un instantane de stock fictif (18 couples produit/magasin) et un facteur de securite de 1,20, l'endpoint POST /api/v1/alertes/rupture identifie {al_sum['critique']} references critiques, {al_sum['attention']} a surveiller et {al_sum['ok']} suffisamment couvertes, avec date estimee de rupture et quantite de commande recommandee.",
        s_body,
    ))
    story.append(RLImage(str(charts["stock_alerts"]), width=16.6 * cm, height=6.4 * cm, kind="proportional"))
    story.append(Paragraph("Figure 5 : Jours de couverture estimes et classification du risque de rupture par reference.", s_cap))
    story.append(PageBreak())

    # Section 6: Verification, tests et latence
    story.append(Paragraph("6. Tests automatises et mesures de performance", s_h1))
    story.append(Paragraph(
        "La suite pytest execute 22 tests automatises sur une base SQLite isolee et des identifiants ephemeres generes a la volee : tests unitaires de causalite des features, validation CSV multi-delimiteurs, integration complete des endpoints REST, controle RBAC (401/403), verification d'absence de secrets dans le journal d'audit, declenchement effectif du quota 429, garde-fou INSUFFICIENT_DATA et verifications de latence.",
        s_body,
    ))
    b_rows = [[Paragraph("Endpoint mesure", s_cell_b), Paragraph("Appels", s_cell_b), Paragraph("Moyenne (ms)", s_cell_b), Paragraph("Mediane (ms)", s_cell_b), Paragraph("p95 (ms)", s_cell_b)]]
    for ep, v in bench_data.items():
        b_rows.append([
            Paragraph(ep, s_cell),
            Paragraph(str(v["runs"]), s_cell),
            Paragraph(fmt_fr(v["mean_ms"], 2), s_cell),
            Paragraph(fmt_fr(v["median_ms"], 2), s_cell),
            Paragraph(fmt_fr(v["p95_ms"], 2), s_cell),
        ])
    btbl = Table(b_rows, colWidths=[7.6 * cm, 2.0 * cm, 2.5 * cm, 2.5 * cm, 2.6 * cm])
    btbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PAPER)]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GRID)),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(btbl)
    story.append(Spacer(1, 0.2 * cm))
    story.append(RLImage(str(charts["latency"]), width=16.6 * cm, height=6.6 * cm, kind="proportional"))
    story.append(Paragraph("Figure 6 : Latence mesuree via TestClient (moyenne et percentile 95). L'endpoint alertes/rupture execute 540 predictions unitaires (~4,77 s) et pourra etre accelere par vectorisation par lot.", s_cap))

    # Section 7: Captures reelles de l'application
    story.append(PageBreak())
    story.append(Paragraph("7. Captures reelles de l'application executee", s_h1))
    shot_pairs = [
        ("01_swagger_openapi.png", "Documentation interactive OpenAPI / Swagger UI (http://127.0.0.1:8000/docs)"),
        ("03_streamlit_dashboard.png", "Tableau de bord commercial Streamlit (KPIs, courbe mensuelle et repartition magasins/categories)"),
        ("04_streamlit_previsions.png", "Prevision PRD-001 / Magasin-Centre avec intervalles empiriques 80 % / 95 % et scenarios"),
        ("05_streamlit_alertes.png", "Extension metier : alertes de rupture de stock et couverture estimee"),
        ("06_streamlit_import.png", "Import CSV defensif : demonstration en direct sur ventes_invalide.csv"),
        ("07_streamlit_evaluation.png", "Comparaison chronologique des 5 modeles et courbe reel vs predit"),
    ]
    for fn, cap in shot_pairs:
        sp_path = SHOTS / fn
        if sp_path.exists():
            # Fit cleanly within page height
            max_h = 7.4 * cm if fn != "04_streamlit_previsions.png" else 8.8 * cm
            story.append(KeepTogether([
                RLImage(str(sp_path), width=16.6 * cm, height=max_h, kind="proportional"),
                Paragraph(cap, s_cap),
            ]))

    # Section 8: Limites & perspectives
    story.append(Paragraph("8. Limites assumees et perspectives", s_h1))
    story.append(Paragraph(
        "Conformement aux exigences academiques, ce prototype presente des limites clairement identifiees : (1) le jeu de donnees est synthetique et ne capture ni jours feries mobiles (Ramadan, Aid), ni ruptures fournisseurs historiques ; (2) les intervalles 80 % et 95 % sont empiriques et ne constituent pas une garantie statistique en cas de changement de regime ; (3) l'inference recursive sur 18 couples pour les alertes de rupture prend ~4,8 s faute de batching vectorise ; (4) le stockage SQLite est adapte au prototypage mono-instance et devrait migrer vers PostgreSQL en production.",
        s_body,
    ))
    story.append(Paragraph(
        "Perspectives prioritaires : vectorisation du calcul des alertes, deploiement conteneurise Docker avec PostgreSQL, integration de variables calendaires reelles (jours feries marocains, meteo) et reentrainement periodique planifie avec suivi des derives de prevision.",
        s_body,
    ))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)


def build_docx(eval_data: dict, bench_data: dict, snap_data: dict, charts: dict[str, Path], out_docx: Path) -> None:
    d = Document()
    style_normal = d.styles["Normal"]
    style_normal.font.name = "Calibri"
    style_normal.font.size = Pt(10)

    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if EMSI_LOGO.exists():
        p.add_run().add_picture(str(EMSI_LOGO), width=Inches(2.1))

    r_k = d.add_paragraph().add_run("DEVELOPPEMENT D'APPLICATIONS INTELLIGENTES | 5IIR - IADATA1 | EMSI RABAT")
    r_k.bold = True
    r_k.font.size = Pt(9)
    r_k.font.color.rgb = RGBColor(0xE0, 0x3E, 0x1A)

    title_p = d.add_paragraph()
    rt = title_p.add_run("Rapport technique : PrevVentes API\nAPI intelligente de prevision des ventes commerciales")
    rt.bold = True
    rt.font.size = Pt(20)

    meta = d.add_table(rows=6, cols=2)
    meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta.style = "Light Grid Accent 1"
    rows_meta = [
        ("Realise par", "Amjad AAYD"),
        ("Encadrant", "Pr. Yassine Rhazali"),
        ("Module", "Developpement d'applications intelligentes (Mini-Projet 04)"),
        ("Annee universitaire", "2026-2027 (EMSI Rabat, 5IIR - IADATA1)"),
        ("Date de presentation", "23 decembre 2026"),
        ("Depot GitHub", "https://github.com/AmjadAAYD/prevision-ventes-api"),
    ]
    for i, (k, v) in enumerate(rows_meta):
        meta.cell(i, 0).text = k
        meta.cell(i, 1).text = v

    d.add_page_break()

    d.add_heading("1. Contexte et architecture", level=1)
    d.add_paragraph(
        "PrevVentes API est une application complete de prevision des ventes commerciales : "
        "interface Streamlit + Plotly (port 8501), API REST FastAPI (port 8000) avec enveloppe JSON "
        "uniforme (Annexe A.2), couche de services metier, moteur scikit-learn et base SQLite/SQLAlchemy 2.x."
    )
    d.add_paragraph(
        "Trois roles RBAC sont appliques cote serveur : commercial, stock et admin. Les mots de passe sont "
        "haches avec Argon2, les jetons JWT HS256 sont signes par un secret lu exclusivement depuis .env, "
        "et les quotas SlowAPI protegent les endpoints sensibles. Le journal d'audit n'enregistre jamais de secret."
    )

    d.add_heading("2. Donnees synthetiques et validation CSV", level=1)
    kpis = snap_data["sales_report"]["kpis"]
    d.add_paragraph(
        f"Le jeu ventes_demo.csv est 100 % synthetique (graine 20261219) : {kpis['total_lignes']} lignes "
        f"sur 730 jours ({kpis['date_min']} a {kpis['date_max']}), 6 produits, 3 magasins fictifs, "
        f"{fmt_fr(kpis['total_quantite'], 0)} unites et {fmt_fr(kpis['total_ca_mad'], 2)} MAD de CA simule."
    )
    d.add_picture(str(charts["monthly_ca"]), width=Inches(6.3))

    d.add_heading("3. Evaluation chronologique des modeles", level=1)
    sp = eval_data["split"]
    d.add_paragraph(
        f"Decoupage strictement chronologique sans fuite de donnees : entrainement {sp['train_start']} au "
        f"{sp['train_end']} ({sp['train_rows']} lignes), test {sp['test_start']} au {sp['test_end']} "
        f"({sp['test_rows']} lignes). Modele retenu : {eval_data['best_model_label']}."
    )
    t = d.add_table(rows=1 + len(eval_data["models"]), cols=5)
    t.style = "Light List Accent 1"
    for j, h in enumerate(["Modele", "MAE", "RMSE", "WAPE (%)", "R2"]):
        t.cell(0, j).text = h
    for i, m in enumerate(eval_data["models"], start=1):
        mt = m["metrics"]
        t.cell(i, 0).text = m["label"]
        t.cell(i, 1).text = fmt_fr(mt["mae"], 3)
        t.cell(i, 2).text = fmt_fr(mt["rmse"], 3)
        t.cell(i, 3).text = f"{fmt_fr(mt['wape'], 2)} %"
        t.cell(i, 4).text = fmt_fr(mt["r2"], 4)
    d.add_picture(str(charts["models_compare"]), width=Inches(6.3))
    d.add_picture(str(charts["actual_vs_pred"]), width=Inches(6.3))

    d.add_heading("4. Previsions, scenarios et alertes de rupture", level=1)
    fc = snap_data["sample_forecast_prd001"]
    d.add_paragraph(
        f"Exemple PRD-001 / Magasin-Centre (horizon 30j central) : {fmt_fr(fc['predicted_total_qty'], 2)} unites "
        f"et {fmt_fr(fc['predicted_total_revenue_mad'], 2)} MAD. Les intervalles 80 % et 95 % sont empiriques "
        f"(quantiles des residus de test) et indicatifs."
    )
    d.add_picture(str(charts["forecast_30d"]), width=Inches(6.3))
    d.add_picture(str(charts["stock_alerts"]), width=Inches(6.3))

    d.add_heading("5. Tests automatises et latence", level=1)
    d.add_paragraph(
        "La suite pytest execute 22 tests (22 reussis) : causalite des features, validation CSV, integration REST, "
        "RBAC, absence de secrets dans les logs, quota 429, historique insuffisant et verification de latence."
    )
    bt = d.add_table(rows=1 + len(bench_data), cols=4)
    bt.style = "Light List Accent 1"
    for j, h in enumerate(["Endpoint", "Moyenne (ms)", "Mediane (ms)", "p95 (ms)"]):
        bt.cell(0, j).text = h
    for i, (ep, v) in enumerate(bench_data.items(), start=1):
        bt.cell(i, 0).text = ep
        bt.cell(i, 1).text = fmt_fr(v["mean_ms"], 2)
        bt.cell(i, 2).text = fmt_fr(v["median_ms"], 2)
        bt.cell(i, 3).text = fmt_fr(v["p95_ms"], 2)
    d.add_picture(str(charts["latency"]), width=Inches(6.3))

    d.add_heading("6. Captures de l'application", level=1)
    for fn, cap in [
        ("01_swagger_openapi.png", "Swagger UI / OpenAPI"),
        ("03_streamlit_dashboard.png", "Tableau de bord commercial"),
        ("04_streamlit_previsions.png", "Previsions et scenarios"),
        ("05_streamlit_alertes.png", "Alertes de rupture"),
        ("06_streamlit_import.png", "Validation CSV sur fichier invalide"),
        ("07_streamlit_evaluation.png", "Evaluation chronologique des modeles"),
    ]:
        sp_path = SHOTS / fn
        if sp_path.exists():
            d.add_picture(str(sp_path), width=Inches(6.2))
            cp = d.add_paragraph(cap)
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    d.add_heading("7. Limites et perspectives", level=1)
    d.add_paragraph(
        "Donnees 100 % synthetiques (hors jours feries mobiles et aleas macroeconomiques), intervalles empiriques "
        "indicatifs, calcul non vectorise pour les alertes multi-couples (~4,77 s) et SQLite mono-instance. "
        "Perspectives : batching d'inference, Docker + PostgreSQL et integration de jours feries reels."
    )

    d.save(str(out_docx))


def main() -> None:
    eval_data = json.loads((DOCS / "evaluation_results.json").read_text(encoding="utf-8"))
    bench_data = json.loads((DOCS / "benchmark_results.json").read_text(encoding="utf-8"))
    snap_data = json.loads((DOCS / "demo_snapshot.json").read_text(encoding="utf-8"))

    charts = make_charts(eval_data, bench_data, snap_data)
    out_pdf = DOCS / "Rapport_Technique_MiniProjet04_Amjad_AAYD.pdf"
    out_docx = DOCS / "Rapport_Technique_MiniProjet04_Amjad_AAYD.docx"

    build_pdf(eval_data, bench_data, snap_data, charts, out_pdf)
    build_docx(eval_data, bench_data, snap_data, charts, out_docx)
    print(f"Generated {out_pdf} ({out_pdf.stat().st_size} B)")
    print(f"Generated {out_docx} ({out_docx.stat().st_size} B)")


if __name__ == "__main__":
    main()
