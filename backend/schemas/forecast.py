"""Forecasting and scenario request schemas."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ForecastRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_code: str = Field(min_length=2, max_length=32)
    store_name: str = Field(min_length=2, max_length=80)
    horizon_days: int = Field(default=30, ge=1, le=90)
    scenario: Literal["conservateur", "central", "optimiste"] = "central"
    promo_multiplier: float = Field(default=1.0, ge=0.5, le=2.0)
    planned_promo: bool = False
    model_name: str | None = Field(default=None, max_length=64)


class ScenarioCompareRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_code: str = Field(min_length=2, max_length=32)
    store_name: str = Field(min_length=2, max_length=80)
    horizons: list[int] = Field(default=[7, 14, 30], min_length=1, max_length=5)
    planned_promo: bool = False


class StockAlertRequest(BaseModel):
    horizon_days: int = Field(default=30, ge=7, le=90)
    safety_factor: float = Field(default=1.20, ge=1.0, le=2.5)
    store_name: str | None = Field(default=None, max_length=80)
