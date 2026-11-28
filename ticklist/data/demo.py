"""Демо-провайдер без интернета: Apple-подобные данные из видео (апрель 2026).

Фундаментал — приблизительные значения (как в макете), свечи — синтетические по форме графика:
рост до 288 $ к декабрю, база 245–288 $, текущая цена 266.17 $.
"""
from __future__ import annotations

import pandas as pd

from ..models import Fundamentals, InsiderTrade, MarketData
from .base import DataProvider
from .synthetic import make_ohlcv

AAPL_ANCHORS = [(0, 165), (150, 200), (250, 232), (290, 270), (300, 288), (320, 252), (335, 280),
                (350, 286), (370, 250), (385, 248), (399, 266.17)]


class DemoProvider(DataProvider):
    def fundamentals(self, ticker: str) -> Fundamentals:
        return Fundamentals(
            ticker=ticker, name="Apple Inc (демо)", sector="Technology", price=266.17, pe=33.68,
            eps_annual=[5.61, 6.11, 6.13, 6.08, 7.46], roe=1.50, current_ratio=0.9, debt_to_equity=1.5,
            net_margin=0.27, peer_net_margins=[0.39, 0.30, 0.07, 0.04, 0.05, 0.10, 0.55, 0.10, 0.35, 0.25],
            fcf_annual=[111e9, 99e9, 108e9], recommendation_mean=2.0, target_price=290.0,
            insider_trades=[InsiderTrade("CEO", False, 0.02), InsiderTrade("Director", False, 0.05)],
        )

    def history(self, ticker: str) -> pd.DataFrame:
        return make_ohlcv(AAPL_ANCHORS, seed=7, spikes={290: 1.8, 335: 1.6})

    def halal_status(self, ticker: str) -> str | None:
        return "compliant"

    def market(self, tickers: tuple[str, ...]) -> MarketData:
        up = make_ohlcv([(0, 480), (399, 640)], seed=3)
        vix = make_ohlcv([(0, 40), (360, 30), (399, 24)], seed=5)
        hist = {t: (vix if t.upper().startswith("VIX") else up) for t in tickers}
        return MarketData(hist, fear_greed=68)
