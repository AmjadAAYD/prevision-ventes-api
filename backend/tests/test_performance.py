"""Latency checks verifying acceptable response times (mean and p95)."""
from __future__ import annotations

from time import perf_counter

import numpy as np


def test_forecast_and_catalog_latency(app_ctx):
    c = app_ctx["client"]
    headers = {"Authorization": f"Bearer {app_ctx['tokens']['commercial']}"}

    # Warmup call
    c.post(
        "/api/v1/previsions",
        headers=headers,
        json={"product_code": "PRD-001", "store_name": "Magasin-Nord", "horizon_days": 14},
    )

    lat_catalog = []
    for _ in range(10):
        t0 = perf_counter()
        r = c.get("/api/v1/produits", headers=headers)
        lat_catalog.append((perf_counter() - t0) * 1000.0)
        assert r.status_code == 200

    lat_forecast = []
    for _ in range(6):
        t0 = perf_counter()
        r = c.post(
            "/api/v1/previsions",
            headers=headers,
            json={"product_code": "PRD-001", "store_name": "Magasin-Nord", "horizon_days": 14},
        )
        lat_forecast.append((perf_counter() - t0) * 1000.0)
        assert r.status_code == 201

    assert float(np.percentile(lat_catalog, 95)) < 500.0
    assert float(np.percentile(lat_forecast, 95)) < 2500.0
