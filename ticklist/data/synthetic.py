"""Генератор синтетических свечей по опорным точкам — для демо и тестов."""
from __future__ import annotations

import numpy as np
import pandas as pd


def make_ohlcv(anchors: list[tuple[int, float]], seed: int = 1, noise: float = 0.006,
               wick: float = 0.004, volume: float = 50e6,
               spikes: dict[int, float] | None = None, end: str = "2026-04-22") -> pd.DataFrame:
    """anchors: [(день, цена), ...] от 0 до n-1. Между ними — линейная интерполяция + шум."""
    rng = np.random.default_rng(seed)
    n = anchors[-1][0] + 1
    xs, ys = zip(*anchors)
    base = np.interp(np.arange(n), xs, ys)
    close = base * (1 + rng.normal(0, noise, n))
    close[-1] = anchors[-1][1]
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, wick, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, wick, n)))
    vol = volume * rng.uniform(0.7, 1.3, n)
    for day, mult in (spikes or {}).items():
        vol[day] *= mult
    idx = pd.bdate_range(end=end, periods=n)
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": vol}, index=idx)
