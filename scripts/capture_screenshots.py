"""Capture real live screenshots of FastAPI Swagger UI and Streamlit pages via Playwright."""
from __future__ import annotations

import os
import time
from pathlib import Path

from dotenv import dotenv_values
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "docs" / "screenshots"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def wait_streamlit_ready(page, timeout_ms: int = 30000) -> None:
    page.wait_for_selector("h2", timeout=timeout_ms)
    time.sleep(2.0)


def main() -> None:
    env_vals = dotenv_values(PROJECT_ROOT / ".env")
    admin_pwd = env_vals.get("DEMO_ADMIN_PASSWORD", "")
    if not admin_pwd:
        raise RuntimeError("Missing DEMO_ADMIN_PASSWORD in .env")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
        page = context.new_page()

        # 1. Swagger UI
        page.goto("http://127.0.0.1:8000/docs", wait_until="networkidle", timeout=30000)
        page.wait_for_selector(".swagger-ui", timeout=15000)
        time.sleep(1.0)
        page.screenshot(path=str(OUT_DIR / "01_swagger_openapi.png"), full_page=False)
        print("Saved 01_swagger_openapi.png")

        # 2. Streamlit Login
        page.goto("http://127.0.0.1:8501", wait_until="networkidle", timeout=30000)
        wait_streamlit_ready(page)
        page.screenshot(path=str(OUT_DIR / "02_streamlit_login.png"), full_page=False)
        print("Saved 02_streamlit_login.png")

        # Login as admin to capture every role-enabled page
        page.get_by_label("Nom d'utilisateur", exact=True).fill("admin")
        page.get_by_label("Mot de passe", exact=True).fill(admin_pwd)
        page.get_by_role("button", name="Se connecter").click()
        page.wait_for_selector("text=Tableau de bord commercial", timeout=20000)
        time.sleep(3.0)
        page.screenshot(path=str(OUT_DIR / "03_streamlit_dashboard.png"), full_page=False)
        print("Saved 03_streamlit_dashboard.png")

        # 4. Previsions & scenarios
        page.get_by_text("Previsions & scenarios", exact=True).click()
        page.wait_for_selector("text=Previsions & comparaison de scenarios", timeout=15000)
        time.sleep(1.2)
        page.get_by_role("button", name="Calculer la prevision").click()
        page.wait_for_selector("text=Demande prevue", timeout=25000)
        time.sleep(2.5)
        page.screenshot(path=str(OUT_DIR / "04_streamlit_previsions.png"), full_page=True)
        print("Saved 04_streamlit_previsions.png")

        # 5. Alertes de rupture
        page.get_by_text("Alertes de rupture", exact=True).click()
        page.wait_for_selector("text=Alertes de risque de rupture de stock", timeout=15000)
        page.wait_for_selector("text=Risque critique", timeout=25000)
        time.sleep(2.5)
        page.screenshot(path=str(OUT_DIR / "05_streamlit_alertes.png"), full_page=False)
        print("Saved 05_streamlit_alertes.png")

        # 6. Import CSV (live upload of malformed CSV to capture rejection summary)
        page.get_by_text("Import CSV", exact=True).click()
        page.wait_for_selector("text=Import & validation des donnees CSV", timeout=15000)
        time.sleep(1.0)
        invalid_csv = PROJECT_ROOT / "data" / "ventes_invalide.csv"
        page.locator("input[type='file']").first.set_input_files(str(invalid_csv))
        time.sleep(2.0)
        page.get_by_role("button", name="Valider et importer via l'API").click()
        time.sleep(2.5)
        page.screenshot(path=str(OUT_DIR / "06_streamlit_import.png"), full_page=False)
        print("Saved 06_streamlit_import.png")

        # 7. Evaluation modeles
        page.get_by_text("Evaluation modeles", exact=True).click()
        page.wait_for_selector("text=Evaluation chronologique des modeles", timeout=15000)
        time.sleep(3.0)
        page.screenshot(path=str(OUT_DIR / "07_streamlit_evaluation.png"), full_page=False)
        print("Saved 07_streamlit_evaluation.png")

        # 8. Administration & audit
        page.get_by_text("Administration", exact=True).click()
        page.wait_for_selector("text=Administration & journal d'audit", timeout=15000)
        time.sleep(1.5)
        page.get_by_text("Journal d'audit", exact=True).click()
        time.sleep(1.8)
        page.screenshot(path=str(OUT_DIR / "08_streamlit_admin_audit.png"), full_page=False)
        print("Saved 08_streamlit_admin_audit.png")

        browser.close()


if __name__ == "__main__":
    main()
