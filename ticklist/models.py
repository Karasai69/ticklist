"""Структуры данных: входные данные и результат анализа."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum

import pandas as pd


class Status(str, Enum):
    PASS = "pass"        # ✅
    PARTIAL = "partial"  # ⚠️
    FAIL = "fail"        # ❌
    NA = "na"            # ➖ неприменимо / нет данных

    @property
    def points(self) -> float | None:
        return {"pass": 1.0, "partial": 0.5, "fail": 0.0}.get(self.value)

    @property
    def icon(self) -> str:
        return {"pass": "✓", "partial": "!", "fail": "✕", "na": "–"}[self.value]


@dataclass
class Check:
    id: str
    section: str          # "market" | "fundamental" | "technical"
    name: str
    status: Status
    value: str            # что показываем пользователю, например "≈ 0.9"
    rule: str             # правило, например "нужно > 1.5"
    detail: str = ""


@dataclass
class InsiderTrade:
    role: str             # "CEO", "CFO", "Director", ...
    is_purchase: bool
    pct_of_holding: float | None = None   # чистая продажа (продал − получил по вестингу) / пакет до продажи
    name: str = ""
    shares: float | None = None           # продано (или куплено) акций за период


@dataclass
class Fundamentals:
    ticker: str
    name: str = ""
    sector: str = ""
    price: float | None = None
    pe: float | None = None
    eps_annual: list[float] = field(default_factory=list)   # от старых к новым
    roe: float | None = None                                # 0.25 = 25%
    current_ratio: float | None = None
    debt_to_equity: float | None = None                     # 1.5 = 150%
    net_margin: float | None = None
    peer_net_margins: list[float] = field(default_factory=list)
    fcf_annual: list[float] = field(default_factory=list)   # от старых к новым
    insider_trades: list[InsiderTrade] | None = None        # None = нет данных
    recommendation_mean: float | None = None
    target_price: float | None = None
    news_sentiment: str | None = None   # "positive" | "mixed" | "negative" | None
    eps_comparable: bool = True         # False: EPS в другой валюте, чем цена, и пересчитать не удалось


@dataclass
class MarketData:
    """Дневные свечи индексов для фильтра рынка + индекс страха/жадности."""
    history: dict[str, pd.DataFrame]
    fear_greed: float | None = None


@dataclass
class TradePlan:
    mode: str                 # "breakout" | "pullback" | "watch"
    entry: float
    stop: float
    target: float
    reward_risk: float
    position_kzt: float
    risk_kzt: float
    profit_kzt: float
    shares: int | None
    warnings: list[str] = field(default_factory=list)


@dataclass
class Verdict:
    code: str      # NOT_HALAL | SKIP_WEAK | WAIT_TREND | WAIT_MARKET | BUY | WAIT_ENTRY
    title: str
    reason: str


@dataclass
class AnalysisResult:
    ticker: str
    name: str
    price: float
    goal: str
    checks: list[Check]
    scores: dict[str, float | None]
    levels: dict[str, float | None]
    plan: TradePlan | None
    verdict: Verdict
    fear_greed: float | None = None

    def by_section(self, section: str) -> list[Check]:
        return [c for c in self.checks if c.section == section]

    def to_dict(self) -> dict:
        d = asdict(self)
        for c in d["checks"]:
            c["status"] = c["status"].value if isinstance(c["status"], Status) else c["status"]
        return d
