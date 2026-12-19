"""HTTP client wrapper for PrevVentes FastAPI backend."""
from __future__ import annotations

import os
from typing import Any

import requests


class ApiError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 0, details: list[Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


class PrevVentesClient:
    def __init__(self, base_url: str | None = None, token: str | None = None, timeout: float = 30.0):
        self.base_url = (base_url or os.getenv("API_BASE_URL", "http://127.0.0.1:8000")).rstrip("/")
        self.token = token
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = self._headers()
        if "headers" in kwargs:
            headers.update(kwargs.pop("headers"))
        try:
            resp = requests.request(method, url, headers=headers, timeout=self.timeout, **kwargs)
        except requests.RequestException as exc:
            raise ApiError("CONNECTION_ERROR", f"API inaccessible sur {self.base_url}: {exc}", 0) from exc

        try:
            payload = resp.json()
        except ValueError:
            raise ApiError("INVALID_RESPONSE", f"Reponse non JSON (HTTP {resp.status_code}).", resp.status_code)

        if resp.status_code >= 400 or not payload.get("success", False):
            err_obj = payload.get("error", {}) if isinstance(payload, dict) else {}
            raise ApiError(
                err_obj.get("code", f"HTTP_{resp.status_code}"),
                err_obj.get("message", f"Erreur HTTP {resp.status_code}"),
                resp.status_code,
                err_obj.get("details", []),
            )
        return payload

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/health")["data"]

    def login(self, username: str, password: str) -> dict[str, Any]:
        return self._request("POST", "/api/v1/auth/login", json={"username": username, "password": password})["data"]

    def register(self, username: str, email: str, password: str, role: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/auth/register",
            json={"username": username, "email": email, "password": password, "role": role},
        )["data"]

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/auth/me")["data"]

    def products(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/produits")["data"]

    def stores(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/magasins")["data"]

    def import_sales_csv(self, filename: str, content: bytes) -> dict[str, Any]:
        files = {"file": (filename, content, "text/csv")}
        return self._request("POST", "/api/v1/donnees/importer", files=files)

    def import_stocks_csv(self, filename: str, content: bytes) -> dict[str, Any]:
        files = {"file": (filename, content, "text/csv")}
        return self._request("POST", "/api/v1/donnees/stocks/importer", files=files)

    def import_history(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/donnees/imports")["data"]

    def create_forecast(
        self,
        *,
        product_code: str,
        store_name: str,
        horizon_days: int,
        scenario: str,
        promo_multiplier: float,
        planned_promo: bool,
    ) -> dict[str, Any]:
        body = {
            "product_code": product_code,
            "store_name": store_name,
            "horizon_days": horizon_days,
            "scenario": scenario,
            "promo_multiplier": promo_multiplier,
            "planned_promo": planned_promo,
        }
        return self._request("POST", "/api/v1/previsions", json=body)["data"]

    def compare_scenarios(
        self,
        *,
        product_code: str,
        store_name: str,
        horizons: list[int],
        planned_promo: bool,
    ) -> dict[str, Any]:
        body = {
            "product_code": product_code,
            "store_name": store_name,
            "horizons": horizons,
            "planned_promo": planned_promo,
        }
        return self._request("POST", "/api/v1/previsions/scenarios", json=body)["data"]

    def list_forecasts(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._request("GET", f"/api/v1/previsions?limit={limit}")["data"]

    def export_forecast_csv(self, forecast_id: str) -> bytes:
        url = f"{self.base_url}/api/v1/previsions/{forecast_id}/export"
        resp = requests.get(url, headers=self._headers(), timeout=self.timeout)
        if resp.status_code >= 400:
            raise ApiError("EXPORT_FAILED", f"Export refuse (HTTP {resp.status_code}).", resp.status_code)
        return resp.content

    def evaluation(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/modeles/evaluation")["data"]

    def retrain_models(self) -> dict[str, Any]:
        return self._request("POST", "/api/v1/modeles/entrainer", timeout=120.0)["data"]

    def sales_report(
        self,
        *,
        date_debut: str | None = None,
        date_fin: str | None = None,
        magasin: str | None = None,
        categorie: str | None = None,
    ) -> dict[str, Any]:
        params = {}
        if date_debut:
            params["date_debut"] = date_debut
        if date_fin:
            params["date_fin"] = date_fin
        if magasin and magasin != "Tous":
            params["magasin"] = magasin
        if categorie and categorie != "Toutes":
            params["categorie"] = categorie
        return self._request("GET", "/api/v1/rapports/ventes", params=params)["data"]

    def stockout_alerts(
        self,
        *,
        horizon_days: int = 30,
        safety_factor: float = 1.2,
        store_name: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "horizon_days": horizon_days,
            "safety_factor": safety_factor,
        }
        if store_name and store_name != "Tous":
            body["store_name"] = store_name
        return self._request("POST", "/api/v1/alertes/rupture", json=body)["data"]

    def admin_users(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/admin/users")["data"]

    def admin_update_role(self, user_id: int, role: str) -> dict[str, Any]:
        return self._request("PATCH", f"/api/v1/admin/users/{user_id}/role", json={"role": role})["data"]

    def admin_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._request("GET", f"/api/v1/admin/audit?limit={limit}")["data"]
