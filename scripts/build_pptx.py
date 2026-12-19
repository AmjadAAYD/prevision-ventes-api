"""Generate Swiss Editorial 16:9 PowerPoint deck (.pptx) for the 10-minute defense of Mini-Projet 04."""
from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CHARTS = DOCS / "charts"
SHOTS = DOCS / "screenshots"
EMSI_LOGO = DOCS / "assets" / "emsi-logo.png"

# Swiss Editorial Plate palette (no neon, no em dashes)
C_PAPER = RGBColor(0xEB, 0xE8, 0xE1)
C_PAPER_CARD = RGBColor(0xF5, 0xF3, 0xEE)
C_GRAPHITE = RGBColor(0x2A, 0x2C, 0x30)
C_GRAPHITE_CARD = RGBColor(0x32, 0x35, 0x3A)
C_INK = RGBColor(0x0E, 0x0E, 0x0D)
C_MUTED_L = RGBColor(0x4F, 0x4D, 0x48)
C_SILVER = RGBColor(0xE6, 0xE8, 0xEB)
C_MUTED_D = RGBColor(0xA8, 0xAD, 0xB4)
C_SIGNAL_L = RGBColor(0xFF, 0x3D, 0x17)
C_SIGNAL_D = RGBColor(0xFF, 0x55, 0x30)
C_OK_L = RGBColor(0x1F, 0x7A, 0x4A)
C_OK_D = RGBColor(0x6F, 0xDC, 0xA0)
C_LINE_L = RGBColor(0xC9, 0xC5, 0xBB)
C_LINE_D = RGBColor(0x47, 0x4A, 0x52)


def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def rect(slide, x, y, w, h, fill: RGBColor, line: RGBColor | None = None, line_pt: float = 1.0):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_pt)
    return sh


def txt(slide, x, y, w, h, content: str, size: float = 14, color: RGBColor = C_INK, bold: bool = False, align=PP_ALIGN.LEFT, font="Segoe UI"):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Pt(2)
    tf.margin_right = Pt(2)
    tf.margin_top = Pt(1)
    tf.margin_bottom = Pt(1)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = content
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.name = font
    r.font.color.rgb = color
    return tb


def chrome(slide, num: str, section: str, title: str, dark: bool = False) -> None:
    bg = C_GRAPHITE if dark else C_PAPER
    fg = C_SILVER if dark else C_INK
    mut = C_MUTED_D if dark else C_MUTED_L
    sig = C_SIGNAL_D if dark else C_SIGNAL_L
    ln = C_LINE_D if dark else C_LINE_L

    set_bg(slide, bg)
    # Top 2pt accent strip
    rect(slide, 0, 0, 13.333, 0.06, sig)
    # Kicker line
    txt(slide, 0.65, 0.30, 8.5, 0.30, f"{num}  /  {section.upper()}", size=9.5, color=sig, bold=True, font="Consolas")
    txt(slide, 9.6, 0.30, 3.08, 0.30, "PREVVENTES API  |  5IIR-IADATA1", size=8.5, color=mut, align=PP_ALIGN.RIGHT, font="Consolas")
    rect(slide, 0.65, 0.62, 12.03, 0.015, ln)
    txt(slide, 0.65, 0.72, 12.0, 0.62, title, size=27, color=fg, bold=True)
    # Footer rail
    rect(slide, 0, 7.12, 13.333, 0.38, C_INK)
    txt(slide, 0.65, 7.19, 8.0, 0.24, "Amjad AAYD  |  EMSI Rabat  |  Encadre par Pr. Yassine Rhazali", size=8.5, color=C_MUTED_D, font="Consolas")
    txt(slide, 10.5, 7.19, 2.18, 0.24, f"SLIDE {num} / 12", size=8.5, color=C_SILVER, bold=True, align=PP_ALIGN.RIGHT, font="Consolas")


def notes(slide, text: str) -> None:
    ns = slide.notes_slide
    ns.notes_text_frame.text = text


def add_img_fit(slide, path: Path, x: float, y: float, max_w: float, max_h: float) -> None:
    from PIL import Image
    if not path.exists():
        return
    with Image.open(path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    ox = x + (max_w - w) / 2
    oy = y + (max_h - h) / 2
    slide.shapes.add_picture(str(path), Inches(ox), Inches(oy), width=Inches(w), height=Inches(h))


def fmt_fr(n: float, dec: int = 2) -> str:
    return f"{n:,.{dec}f}".replace(",", " ").replace(".", ",")


def main() -> None:
    eval_data = json.loads((DOCS / "evaluation_results.json").read_text(encoding="utf-8"))
    bench_data = json.loads((DOCS / "benchmark_results.json").read_text(encoding="utf-8"))
    snap_data = json.loads((DOCS / "demo_snapshot.json").read_text(encoding="utf-8"))

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 01: COVER (Light bone paper)
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_PAPER)
    rect(s1, 0, 0, 13.333, 0.08, C_SIGNAL_L)
    if EMSI_LOGO.exists():
        add_img_fit(s1, EMSI_LOGO, 0.65, 0.45, 2.7, 1.0)
    txt(s1, 8.2, 0.65, 4.48, 0.35, "MINI-PROJET 04  |  23 DECEMBRE 2026", size=10, color=C_SIGNAL_L, bold=True, align=PP_ALIGN.RIGHT, font="Consolas")
    rect(s1, 0.65, 1.75, 12.03, 0.02, C_INK)
    txt(s1, 0.65, 2.05, 11.8, 0.38, "DEVELOPPEMENT D'APPLICATIONS INTELLIGENTES  |  5IIR - IADATA1", size=11, color=C_MUTED_L, bold=True, font="Consolas")
    txt(s1, 0.65, 2.55, 11.8, 1.65, "API intelligente de prevision\ndes ventes commerciales", size=48, color=C_INK, bold=True)
    txt(s1, 0.65, 4.40, 9.8, 0.75, "FastAPI, validation CSV stricte, modelisation chronologique scikit-learn,\ninterface Streamlit et alertes de rupture de stock.", size=18, color=C_MUTED_L)
    # Bottom metadata strip
    rect(s1, 0.65, 5.55, 12.03, 1.25, C_PAPER_CARD, C_INK, 1.5)
    cols = [
        ("REALISE PAR", "Amjad AAYD"),
        ("ENCADRE PAR", "Pr. Yassine Rhazali"),
        ("FORMATION", "EMSI Rabat | 5IIR-IADATA1"),
        ("DUREE", "10 min (Slides + Demo)"),
    ]
    for i, (k, v) in enumerate(cols):
        cx = 0.90 + i * 2.95
        txt(s1, cx, 5.78, 2.7, 0.25, k, size=9, color=C_SIGNAL_L, bold=True, font="Consolas")
        txt(s1, cx, 6.08, 2.7, 0.45, v, size=14.5, color=C_INK, bold=True)
    notes(s1, "0:00 - 0:30. Presenter le sujet Mini-Projet 04, la stack FastAPI/scikit-learn/Streamlit et la date de soutenance.")

    # SLIDE 02: PROBLEMATIQUE & PLAN (Dark graphite)
    s2 = prs.slides.add_slide(blank)
    chrome(s2, "02", "Cadrage", "Anticiper la demande sans surestimer la certitude", dark=True)
    rect(s2, 0.65, 1.65, 5.75, 4.95, C_GRAPHITE_CARD, C_LINE_D, 1.2)
    txt(s2, 0.95, 1.92, 5.1, 0.3, "PROBLEMATIQUE METIER", size=10, color=C_SIGNAL_D, bold=True, font="Consolas")
    txt(s2, 0.95, 2.35, 5.15, 0.85, "Ruptures couteuses ou surstockage\nfaute de previsions fiables.", size=20, color=C_SILVER, bold=True)
    bullets_s2 = [
        "Importer des historiques CSV sales ou heterogenes sans corrompre la base.",
        "Comparer plusieurs horizons et scenarios (conservateur, central, optimiste).",
        "Rendre l'incertitude visible via des intervalles empiriques 80 % et 95 %.",
        "Transformer la prevision en action concrete (alertes de rupture de stock).",
    ]
    for i, b in enumerate(bullets_s2):
        rect(s2, 0.95, 3.55 + i * 0.72, 0.14, 0.14, C_SIGNAL_D)
        txt(s2, 1.22, 3.47 + i * 0.72, 4.9, 0.6, b, size=13.5, color=C_SILVER)
    rect(s2, 6.75, 1.65, 5.93, 4.95, C_GRAPHITE_CARD, C_SIGNAL_D, 1.8)
    txt(s2, 7.05, 1.92, 5.3, 0.3, "DEROULE DE LA PRESENTATION (10 MIN)", size=10, color=C_SIGNAL_D, bold=True, font="Consolas")
    steps = [
        ("00:00 - 01:30", "Cadrage, donnees & validation CSV"),
        ("01:30 - 03:00", "Architecture, contrat REST & securite"),
        ("03:00 - 04:30", "Demarche ML & resultats chronologiques"),
        ("04:30 - 07:30", "Demonstration live VS Code + Streamlit"),
        ("07:30 - 08:45", "Extension rupture, tests & latence"),
        ("08:45 - 10:00", "Limites assumees & conclusion"),
    ]
    for i, (t, label) in enumerate(steps):
        yy = 2.48 + i * 0.64
        txt(s2, 7.05, yy, 1.95, 0.35, t, size=11, color=C_SIGNAL_D, bold=True, font="Consolas")
        txt(s2, 9.05, yy, 3.4, 0.4, label, size=13, color=C_SILVER)
        if i < len(steps) - 1:
            rect(s2, 7.05, yy + 0.47, 5.3, 0.012, C_LINE_D)
    notes(s2, "0:30 - 1:00. Cadrer le probleme et annoncer le timing precis slides + demo VS Code.")

    # SLIDE 03: ARCHITECTURE EN COUCHES (Light)
    s3 = prs.slides.add_slide(blank)
    chrome(s3, "03", "Architecture", "Cinq couches decouplees de bout en bout", dark=False)
    layers = [
        ("1", "INTERFACE WEB", "Streamlit + Plotly (:8501)", "7 pages interactives, apercu CSV, bandes 80%/95%, export", C_PAPER_CARD, C_INK),
        ("2", "API REST FASTAPI", "Uvicorn + Pydantic v2 (:8000)", "Enveloppe JSON uniforme, OpenAPI /docs, HTTP 200 a 503", C_PAPER_CARD, C_SIGNAL_L),
        ("3", "SECURITE & AUDIT", "Argon2 + JWT HS256 + SlowAPI", "RBAC (commercial/stock/admin), quotas 429, logs sans secrets", C_PAPER_CARD, C_INK),
        ("4", "SERVICES & IA", "pandas + scikit-learn", "Validation stricte, features causales, 5 modeles, alertes", C_PAPER_CARD, C_SIGNAL_L),
        ("5", "PERSISTANCE", "SQLAlchemy 2.x + SQLite", "9 tables relationnelles + artefacts joblib (pret PostgreSQL)", C_INK, C_INK),
    ]
    for i, (idx, tag, tech, desc, bgc, brd) in enumerate(layers):
        yy = 1.62 + i * 1.04
        is_inv = bgc == C_INK
        rect(s3, 0.65, yy, 12.03, 0.84, bgc, brd, 1.5)
        rect(s3, 0.65, yy, 0.72, 0.84, C_SIGNAL_L if not is_inv else C_SIGNAL_D)
        txt(s3, 0.65, yy + 0.22, 0.72, 0.4, idx, size=18, color=C_PAPER, bold=True, align=PP_ALIGN.CENTER, font="Consolas")
        txt(s3, 1.60, yy + 0.14, 2.7, 0.26, tag, size=9.5, color=C_SIGNAL_D if is_inv else C_SIGNAL_L, bold=True, font="Consolas")
        txt(s3, 1.60, yy + 0.41, 3.6, 0.35, tech, size=14.5, color=C_PAPER if is_inv else C_INK, bold=True)
        txt(s3, 5.55, yy + 0.28, 6.85, 0.36, desc, size=13, color=C_MUTED_D if is_inv else C_MUTED_L)
    notes(s3, "1:00 - 1:45. Insister sur la separation claire backend/ai/schemas/repositories conforme a l'Annexe A.1.")

    # SLIDE 04: DONNEES & VALIDATION (Dark)
    s4 = prs.slides.add_slide(blank)
    chrome(s4, "04", "Donnees", "13 140 ventes synthetiques et import CSV defensif", dark=True)
    kpis = snap_data["sales_report"]["kpis"]
    kpi_items = [
        ("13 140", "Lignes quotidiennes"),
        ("730 jours", "2024-12 a 2026-11"),
        ("28,51 M", "CA simule (MAD)"),
        ("6 x 3", "Produits x magasins"),
    ]
    for i, (big, sub) in enumerate(kpi_items):
        bx = 0.65 + i * 3.07
        rect(s4, bx, 1.60, 2.82, 1.20, C_GRAPHITE_CARD, C_LINE_D, 1.2)
        txt(s4, bx + 0.22, 1.78, 2.4, 0.52, big, size=28, color=C_SIGNAL_D if i == 2 else C_SILVER, bold=True, font="Consolas")
        txt(s4, bx + 0.22, 2.34, 2.4, 0.32, sub, size=11, color=C_MUTED_D)
    rect(s4, 0.65, 3.05, 7.65, 3.70, RGBColor(0xFF, 0xFF, 0xFF), C_LINE_D, 1.0)
    add_img_fit(s4, CHARTS / "chart_monthly_ca.png", 0.72, 3.12, 7.50, 3.55)
    rect(s4, 8.58, 3.05, 4.10, 3.70, C_GRAPHITE_CARD, C_SIGNAL_D, 1.5)
    txt(s4, 8.85, 3.28, 3.5, 0.3, "REGLES DE VALIDATION CSV", size=9.5, color=C_SIGNAL_D, bold=True, font="Consolas")
    rules = [
        "Extension .csv & taille <= 5 Mo",
        "Separateur ',' ou ';' auto-detecte",
        "Colonnes obligatoires verifiees",
        "Dates valides & quantites >= 0",
        "Prix > 0 & deduplication base",
        "Jeux tests : invalide (12l) + court (10j)",
    ]
    for i, rl in enumerate(rules):
        txt(s4, 8.85, 3.72 + i * 0.47, 3.6, 0.4, f"-> {rl}", size=11.8, color=C_SILVER)
    notes(s4, "1:45 - 2:15. Preciser que toutes les donnees sont 100 % synthetiques (graine fixe 20261219, aucune donnee reelle).")

    # SLIDE 05: CONTRAT API & SECURITE (Light)
    s5 = prs.slides.add_slide(blank)
    chrome(s5, "05", "Securite & REST", "Contrat uniforme Annexe A.2 et controle RBAC strict", dark=False)
    rect(s5, 0.65, 1.62, 6.25, 5.08, C_PAPER_CARD, C_INK, 1.3)
    txt(s5, 0.92, 1.85, 5.7, 0.3, "PRINCIPAUX ENDPOINTS /API/V1", size=9.5, color=C_SIGNAL_L, bold=True, font="Consolas")
    eps = [
        ("POST", "/auth/login", "JWT Bearer (20/min)"),
        ("POST", "/donnees/importer", "CSV + validation (10/min)"),
        ("GET", "/produits | /magasins", "Catalogue & filtres"),
        ("POST", "/previsions", "Horizon 1-90j + bandes"),
        ("POST", "/previsions/scenarios", "Comparaison 3 scenarios"),
        ("GET", "/previsions/{id}/export", "Export CSV telechargeable"),
        ("GET", "/modeles/evaluation", "MAE / RMSE / WAPE / R2"),
        ("POST", "/alertes/rupture", "Extension stockout"),
        ("GET", "/admin/audit", "Logs admin sans secrets"),
    ]
    for i, (mth, path, note) in enumerate(eps):
        yy = 2.28 + i * 0.47
        c_m = C_SIGNAL_L if mth == "POST" else C_OK_L
        rect(s5, 0.92, yy + 0.04, 0.78, 0.28, c_m)
        txt(s5, 0.92, yy + 0.05, 0.78, 0.26, mth, size=8.5, color=C_PAPER, bold=True, align=PP_ALIGN.CENTER, font="Consolas")
        txt(s5, 1.82, yy + 0.02, 2.85, 0.32, path, size=10.2, color=C_INK, bold=True, font="Consolas")
        txt(s5, 4.70, yy + 0.03, 2.05, 0.32, note, size=9.8, color=C_MUTED_L)

    rect(s5, 7.20, 1.62, 5.48, 2.42, C_INK, C_INK, 1.3)
    txt(s5, 7.45, 1.82, 5.0, 0.26, "ENVELOPPE JSON UNIFORME (ANNEXE A.2)", size=9.2, color=C_SIGNAL_D, bold=True, font="Consolas")
    txt(
        s5, 7.45, 2.15, 5.0, 1.75,
        '{\n  "success": false,\n  "error": {\n    "code": "INSUFFICIENT_DATA",\n    "message": "10 jours < 28 requis",\n    "details": []\n  }\n}',
        size=11.5, color=C_SILVER, font="Consolas",
    )
    rect(s5, 7.20, 4.24, 5.48, 2.46, C_PAPER_CARD, C_SIGNAL_L, 1.5)
    txt(s5, 7.45, 4.46, 5.0, 0.26, "GARANTIES SECURITE (ANNEXE A.4)", size=9.2, color=C_SIGNAL_L, bold=True, font="Consolas")
    sec_pts = [
        "Argon2id (mots de passe) + JWT HS256 expirant",
        "Cle JWT & mots de passe uniquement dans .env",
        "Auto-inscription bloquee au role admin (422)",
        "Audit JSONL + SQLite : zero jeton / secret logue",
    ]
    for i, sp in enumerate(sec_pts):
        txt(s5, 7.45, 4.86 + i * 0.43, 5.0, 0.38, f"[OK] {sp}", size=11.5, color=C_INK, bold=False)
    notes(s5, "2:15 - 3:00. Souligner le format uniforme Annexe A.2 et la preuve par test que les secrets ne sont pas journalises.")

    # SLIDE 06: DEMARCHE ML & COMPARISON (Dark)
    s6 = prs.slides.add_slide(blank)
    chrome(s6, "06", "Modelisation IA", "HistGradientBoosting bat nettement les baselines (-38 % RMSE)", dark=True)
    rect(s6, 0.65, 1.62, 7.65, 4.95, RGBColor(0xFF, 0xFF, 0xFF), C_LINE_D, 1.0)
    add_img_fit(s6, CHARTS / "chart_models_compare.png", 0.72, 1.95, 7.50, 4.30)
    rect(s6, 8.58, 1.62, 4.10, 4.95, C_GRAPHITE_CARD, C_SIGNAL_D, 1.5)
    txt(s6, 8.85, 1.85, 3.6, 0.3, "PROTOCOLE SANS FUITE", size=9.5, color=C_SIGNAL_D, bold=True, font="Consolas")
    txt(s6, 8.85, 2.22, 3.55, 0.85, "Train : 2024-12-29 -> 2026-09-01\nTest  : 2026-09-02 -> 2026-11-30\n(90 jours hors echantillon)", size=10.8, color=C_SILVER, font="Consolas")
    rect(s6, 8.85, 3.22, 3.55, 0.015, C_LINE_D)
    txt(s6, 8.85, 3.40, 3.55, 0.28, "MODELE SELECTIONNE", size=9.5, color=C_OK_D, bold=True, font="Consolas")
    txt(s6, 8.85, 3.72, 3.55, 0.42, "HistGradientBoosting", size=19, color=C_SILVER, bold=True)
    for i, (k, v) in enumerate([("MAE", "6,266 u."), ("RMSE", "8,274 u."), ("WAPE", "11,74 %"), ("R2", "0,9199")]):
        yy = 4.32 + i * 0.48
        txt(s6, 8.85, yy, 1.5, 0.32, k, size=12, color=C_MUTED_D, font="Consolas")
        txt(s6, 10.6, yy, 1.8, 0.32, v, size=14, color=C_SIGNAL_D if k == "RMSE" else C_SILVER, bold=True, align=PP_ALIGN.RIGHT, font="Consolas")
    notes(s6, "3:00 - 3:50. Insister sur le decalage causal shift(1), le split chronologique strict et la comparaison aux 2 baselines.")

    # SLIDE 07: ADEQUATION REEL VS PREDIT (Light)
    s7 = prs.slides.add_slide(blank)
    chrome(s7, "07", "Evaluation test", "Suivi fidele des cycles hebdomadaires et promotions", dark=False)
    rect(s7, 0.65, 1.62, 12.03, 4.15, RGBColor(0xFF, 0xFF, 0xFF), C_INK, 1.2)
    add_img_fit(s7, CHARTS / "chart_actual_vs_pred.png", 0.80, 1.72, 11.73, 3.95)
    for i, (k, v, d) in enumerate([
        ("GAIN VS NAIVE (J-7)", "-38,0 %", "RMSE 13,35 -> 8,27"),
        ("GAIN VS MM 7 JOURS", "-34,6 %", "RMSE 12,66 -> 8,27"),
        ("INCERTITUDE", "80 % / 95 %", "Quantiles residus test"),
    ]):
        bx = 0.65 + i * 4.10
        rect(s7, bx, 5.95, 3.83, 0.92, C_PAPER_CARD, C_SIGNAL_L if i == 0 else C_LINE_L, 1.3)
        txt(s7, bx + 0.2, 6.07, 3.4, 0.22, k, size=8.5, color=C_SIGNAL_L, bold=True, font="Consolas")
        txt(s7, bx + 0.2, 6.32, 1.85, 0.42, v, size=20, color=C_INK, bold=True, font="Consolas")
        txt(s7, bx + 1.95, 6.40, 1.75, 0.32, d, size=10, color=C_MUTED_L, align=PP_ALIGN.RIGHT)
    notes(s7, "3:50 - 4:30. Montrer que le modele suit la saisonnalite hebdomadaire et les pics de fin de mois/promotion.")

    # SLIDE 08: DEMO LIVE CHECKPOINT (Dark split accent)
    s8 = prs.slides.add_slide(blank)
    chrome(s8, "08", "Demonstration VS Code", "Parcours live execute en direct (3 minutes)", dark=True)
    rect(s8, 0.65, 1.72, 5.9, 4.95, RGBColor(0xFF, 0xFF, 0xFF), C_LINE_D, 1.2)
    add_img_fit(s8, SHOTS / "01_swagger_openapi.png", 0.72, 1.79, 5.76, 4.80)
    rect(s8, 6.85, 1.72, 5.83, 4.95, C_GRAPHITE_CARD, C_SIGNAL_D, 1.8)
    txt(s8, 7.15, 1.98, 5.2, 0.3, "CHECKLIST DEMO EN DIRECT (VS CODE)", size=10, color=C_SIGNAL_D, bold=True, font="Consolas")
    demo_steps = [
        ("1", "API FastAPI & Swagger (/docs)", "Tester /api/v1/health et /auth/login"),
        ("2", "Tableau de bord Streamlit", "Filtres magasin, categorie, KPI CA"),
        ("3", "Import CSV defensif", "Charger ventes_invalide.csv -> rejets"),
        ("4", "Prevision 30j + export CSV", "PRD-001, bandes 80%/95%, 3 scenarios"),
        ("5", "Alertes de rupture & Audit", "Risques critique/attention + logs sans secrets"),
    ]
    for i, (n, h, sub) in enumerate(demo_steps):
        yy = 2.52 + i * 0.79
        rect(s8, 7.15, yy + 0.04, 0.42, 0.42, C_SIGNAL_D)
        txt(s8, 7.15, yy + 0.09, 0.42, 0.34, n, size=14, color=C_INK, bold=True, align=PP_ALIGN.CENTER, font="Consolas")
        txt(s8, 7.75, yy, 4.65, 0.3, h, size=14, color=C_SILVER, bold=True)
        txt(s8, 7.75, yy + 0.30, 4.65, 0.28, sub, size=11, color=C_MUTED_D)
    notes(s8, "4:30 - 7:30. Basculer vers VS Code (scripts/start_demo.ps1 deja lance), montrer Swagger puis les 5 etapes Streamlit.")

    # SLIDE 09: PREVISIONS & SCENARIOS (Light)
    s9 = prs.slides.add_slide(blank)
    chrome(s9, "09", "Interface Streamlit", "Prevision multi-horizon avec bandes empiriques et export CSV", dark=False)
    rect(s9, 0.65, 1.58, 7.7, 5.15, RGBColor(0xFF, 0xFF, 0xFF), C_INK, 1.2)
    add_img_fit(s9, SHOTS / "04_streamlit_previsions.png", 0.72, 1.65, 7.56, 5.00)
    rect(s9, 8.60, 1.58, 4.08, 5.15, C_PAPER_CARD, C_LINE_L, 1.3)
    txt(s9, 8.86, 1.82, 3.55, 0.28, "EXEMPLE PRD-001 / CENTRE", size=9.5, color=C_SIGNAL_L, bold=True, font="Consolas")
    txt(s9, 8.86, 2.15, 3.55, 0.45, "1 423,8 u.  /  30 j", size=22, color=C_INK, bold=True, font="Consolas")
    txt(s9, 8.86, 2.60, 3.55, 0.32, "CA central estime : 130 825 MAD", size=12, color=C_MUTED_L)
    rect(s9, 8.86, 3.05, 3.55, 0.015, C_LINE_L)
    for i, row in enumerate(snap_data["sample_scenarios_prd001"]["comparaison"]):
        yy = 3.25 + i * 0.92
        txt(s9, 8.86, yy, 3.55, 0.26, f"HORIZON {row['horizon_jours']} JOURS", size=9, color=C_SIGNAL_L, bold=True, font="Consolas")
        txt(
            s9, 8.86, yy + 0.27, 3.55, 0.48,
            f"Cons. {fmt_fr(row['conservateur_quantite'],0)} | Cent. {fmt_fr(row['central_quantite'],0)} | Opt. {fmt_fr(row['optimiste_quantite'],0)} u.",
            size=10.5, color=C_INK, bold=True,
        )
    txt(s9, 8.86, 6.08, 3.55, 0.48, "Intervalles indicatifs, jamais presentes comme une certitude.", size=9.8, color=C_MUTED_L)
    notes(s9, "Back-up visuel si le projecteur coupe ou pour recapituler rapidement les chiffres cles des scenarios.")

    # SLIDE 10: EXTENSION ALERTES DE RUPTURE (Dark)
    s10 = prs.slides.add_slide(blank)
    chrome(s10, "10", "Extension metier", "Detection proactive des risques de rupture de stock", dark=True)
    rect(s10, 0.65, 1.62, 8.0, 5.0, RGBColor(0xFF, 0xFF, 0xFF), C_LINE_D, 1.0)
    add_img_fit(s10, CHARTS / "chart_stock_alerts.png", 0.72, 1.75, 7.86, 4.72)
    al_sum = snap_data["stock_alerts"]["summary"]
    cards = [
        ("CRITIQUE", str(al_sum["critique"]), "couverture <= delai + 2j", C_SIGNAL_D),
        ("ATTENTION", str(al_sum["attention"]), "couverture <= delai + 10j", RGBColor(0xF5, 0x9E, 0x0B)),
        ("SUFFISANT", str(al_sum["ok"]), "stock sain (> 15j env.)", C_OK_D),
    ]
    for i, (lbl, val, desc, col) in enumerate(cards):
        yy = 1.62 + i * 1.72
        rect(s10, 8.95, yy, 3.73, 1.54, C_GRAPHITE_CARD, col, 1.6)
        txt(s10, 9.22, yy + 0.18, 3.2, 0.25, lbl, size=9.5, color=col, bold=True, font="Consolas")
        txt(s10, 9.22, yy + 0.45, 1.6, 0.60, val, size=34, color=C_SILVER, bold=True, font="Consolas")
        txt(s10, 9.22, yy + 1.08, 3.2, 0.30, desc, size=10.5, color=C_MUTED_D)
    notes(s10, "7:30 - 8:10. Presenter l'extension facultative demandee dans le sujet (risque de rupture + commande recommandee).")

    # SLIDE 11: TESTS & LATENCE (Light)
    s11 = prs.slides.add_slide(blank)
    chrome(s11, "11", "Qualite & Performance", "22 tests pytest reussis et latences p95 mesurees", dark=False)
    rect(s11, 0.65, 1.62, 7.65, 4.95, RGBColor(0xFF, 0xFF, 0xFF), C_INK, 1.2)
    add_img_fit(s11, CHARTS / "chart_latency.png", 0.72, 1.85, 7.50, 4.50)
    rect(s11, 8.58, 1.62, 4.10, 4.95, C_PAPER_CARD, C_SIGNAL_L, 1.5)
    txt(s11, 8.85, 1.86, 3.55, 0.28, "COUVERTURE PYTEST (22 / 22)", size=9.5, color=C_SIGNAL_L, bold=True, font="Consolas")
    cov_items = [
        ("Unitaires features", "3 tests (causalite)"),
        ("Validation CSV", "4 tests (';', doublons)"),
        ("Integration REST", "5 tests (201/404/422)"),
        ("Securite & RBAC", "6 tests (401/403/429)"),
        ("Modele IA & gardes", "3 tests (<28j, scenarios)"),
        ("Performance p95", "1 test automatique"),
    ]
    for i, (k, v) in enumerate(cov_items):
        yy = 2.30 + i * 0.68
        txt(s11, 8.85, yy, 3.55, 0.28, f"[OK] {k}", size=12, color=C_INK, bold=True)
        txt(s11, 9.25, yy + 0.28, 3.15, 0.26, v, size=10, color=C_MUTED_L, font="Consolas")
    notes(s11, "8:10 - 8:45. Rappeler que l'endpoint alertes/rupture (~4,77 s) sera accelere par prediction vectorisee en lot.")

    # SLIDE 12: LIMITES, PERSPECTIVES & CONCLUSION (Dark)
    s12 = prs.slides.add_slide(blank)
    chrome(s12, "12", "Bilan & Perspectives", "Limites assumees et evolution vers la production", dark=True)
    rect(s12, 0.65, 1.68, 5.85, 4.15, C_GRAPHITE_CARD, C_LINE_D, 1.3)
    txt(s12, 0.95, 1.94, 5.2, 0.30, "LIMITES IDENTIFIEES", size=10, color=C_SIGNAL_D, bold=True, font="Consolas")
    lims = [
        "Donnees 100 % synthetiques (hors feries mobiles type Ramadan).",
        "Intervalles 80 % / 95 % empiriques et non garantis.",
        "Alertes sur 18 couples : 4,77 s (540 appels unitaires).",
        "Base SQLite adaptee au prototype mono-instance.",
    ]
    for i, lm in enumerate(lims):
        txt(s12, 0.95, 2.45 + i * 0.78, 5.25, 0.62, f"-  {lm}", size=13.5, color=C_SILVER)

    rect(s12, 6.83, 1.68, 5.85, 4.15, C_GRAPHITE_CARD, C_OK_D, 1.5)
    txt(s12, 7.13, 1.94, 5.2, 0.30, "PERSPECTIVES CONCRETES", size=10, color=C_OK_D, bold=True, font="Consolas")
    persp = [
        "Batcher les predictions multi-couples (cible < 250 ms).",
        "Conteneurisation Docker Compose + PostgreSQL.",
        "Ajouter calendrier marocain officiel & signaux meteo.",
        "Reentrainement planifie et suivi de derive (drift).",
    ]
    for i, pr in enumerate(persp):
        txt(s12, 7.13, 2.45 + i * 0.78, 5.25, 0.62, f"+  {pr}", size=13.5, color=C_SILVER)

    rect(s12, 0.65, 6.08, 12.03, 0.78, C_SIGNAL_D)
    txt(s12, 0.95, 6.26, 7.2, 0.42, "Merci pour votre attention. Questions ?", size=18, color=C_INK, bold=True)
    txt(s12, 7.8, 6.32, 4.6, 0.32, "github.com/AmjadAAYD/prevision-ventes-api", size=11, color=C_INK, bold=True, align=PP_ALIGN.RIGHT, font="Consolas")
    notes(s12, "8:45 - 10:00. Conclure sobrement sur les limites, le lien GitHub public et ouvrir les questions.")

    out_pptx = DOCS / "Presentation_MiniProjet04_Amjad_AAYD.pptx"
    prs.save(str(out_pptx))
    print(f"Generated {out_pptx} ({out_pptx.stat().st_size} B, {len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
