"""API latency benchmark script (mean, median, p95, p99) saved to docs/benchmark_results.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
from dotenv import dotenv_values
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import get_settings
from backend.app.main import create_app


def measure(fn, runs: int = 20, warmup: int = 2) -> dict[str, float]:
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(runs):
        t0 = perf_counter()
        resp = fn()
        elapsed = (perf_counter() - t0) * 1000.0
        assert resp.status_code in (200, 201), f"Unexpected HTTP {resp.status_code}: {resp.text[:200]}"
        samples.append(elapsed)
    arr = np.asarray(samples, dtype=float)
    return {
        "runs": runs,
        "min_ms": round(float(arr.min()), 2),
        "mean_ms": round(float(arr.mean()), 2),
        "median_ms": round(float(np.median(arr)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "max_ms": round(float(arr.max()), 2),
    }


def main() -> None:
    env_vals = dotenv_values(PROJECT_ROOT / ".env")
    settings = get_settings()
    settings.rate_limit_enabled = False
    app = create_app(settings)
    client = TestClient(app)

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "commercial", "password": env_vals.get("DEMO_COMMERCIAL_PASSWORD", "")},
    )
    assert login.status_code == 200, "Run scripts/init_demo.py first."
    token = login.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    results = {
        "GET /api/v1/health": measure(lambda: client.get("/api/v1/health"), runs=30),
        "GET /api/v1/produits": measure(lambda: client.get("/api/v1/produits", headers=headers), runs=30),
        "GET /api/v1/rapports/ventes": measure(
            lambda: client.get("/api/v1/rapports/ventes", headers=headers), runs=20
        ),
        "GET /api/v1/modeles/evaluation": measure(
            lambda: client.get("/api/v1/modeles/evaluation", headers=headers), runs=25
        ),
        "POST /api/v1/previsions (30j)": measure(
            lambda: client.post(
                "/api/v1/previsions",
                headers=headers,
                json={
                    "product_code": "PRD-001",
                    "store_name": "Magasin-Centre",
                    "horizon_days": 30,
                    "scenario": "central",
                },
            ),
            runs=15,
            warmup=2,
        ),
        "POST /api/v1/previsions/scenarios (7/14/30j)": measure(
            lambda: client.post(
                "/api/v1/previsions/scenarios",
                headers=headers,
                json={
                    "product_code": "PRD-001",
                    "store_name": "Magasin-Centre",
                    "horizons": [7, 14, 30],
                },
            ),
            runs=10,
            warmup=1,
        ),
        "POST /api/v1/alertes/rupture (18 couples)": measure(
            lambda: client.post(
                "/api/v1/alertes/rupture",
                headers=headers,
                json={"horizon_days": 30, "safety_factor": 1.2},
            ),
            runs=8,
            warmup=1,
        ),
    }

    out = PROJECT_ROOT / "docs" / "benchmark_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in results.items():
        print(f"{k:46s} mean={v['mean_ms']:7.2f} ms  median={v['median_ms']:7.2f} ms  p95={v['p95_ms']:7.2f} ms")


if __name__ == "__main__":
    main()
