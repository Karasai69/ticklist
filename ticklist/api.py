"""Слой между ядром и веб-сервером: разбирает параметры запроса и собирает JSON для интерфейса.

Не зависит от Django — его можно тестировать обычным pytest, а Django-view остаётся в 10 строк.
"""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

import pandas as pd

from .analyzer import analyze
from .config import Settings
from .data.base import DataProvider
from .indicators import sma
from .models import Status
from .summary import build_summary

TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,9}$")
CACHE_TTL = 15 * 60          # анализ тикера кэшируем на 15 минут
CHART_DAYS = 200             # сколько последних свечей отдаём для графика

# Конкуренты по умолчанию для сравнения маржи. Можно переопределить файлом peers.json или параметром ?peers=
DEFAULT_PEERS: dict[str, list[str]] = {
    "AAPL": ["MSFT", "GOOGL", "DELL", "HPQ", "SONY"],
    "MSFT": ["AAPL", "GOOGL", "ORCL", "ADBE", "CRM"],
    "NVDA": ["AMD", "AVGO", "INTC", "QCOM", "MRVL"],
    "AMD": ["NVDA", "INTC", "QCOM", "AVGO", "MRVL"],
    "GOOGL": ["MSFT", "META", "AMZN", "AAPL", "ORCL"],
    "META": ["GOOGL", "SNAP", "PINS", "MSFT", "AMZN"],
    "AMZN": ["WMT", "COST", "MSFT", "GOOGL", "BABA"],
    "TSLA": ["GM", "F", "TM", "RIVN", "LCID"],
    "KAP.IL": ["CCJ", "UEC", "NXE", "DNN", "UUUU"],      # Казатомпром: урановые компании
}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


# ---------------------------------------------------------------- кэш в памяти процесса
_cache: dict[tuple, tuple[float, dict]] = {}
_lock = threading.Lock()


def _cached(key: tuple, ttl: float, build):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    value = build()
    with _lock:
        _cache[key] = (now, value)
    return value


def clear_cache() -> None:
    with _lock:
        _cache.clear()


# ---------------------------------------------------------------- разбор параметров
def _num(params: Mapping[str, str], key: str, default: float | None, lo: float, hi: float) -> float | None:
    raw = (params.get(key) or "").strip()
    if not raw:
        return default
    try:
        v = float(raw.replace(" ", "").replace(",", "."))
    except ValueError:
        raise ApiError(400, f"Параметр {key} должен быть числом")
    if not lo <= v <= hi:
        raise ApiError(400, f"Параметр {key} должен быть от {lo:g} до {hi:g}")
    return v


def _load_json(path: str | Path | None) -> dict:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def parse_params(ticker: str, params: Mapping[str, str], halal_file=None, peers_file=None) -> dict:
    t = (ticker or "").strip().upper()
    if not TICKER_RE.match(t):
        raise ApiError(400, "Неверный тикер. Пример: AAPL, MSFT, BRK-B")
    goal = (params.get("goal") or "swing").strip()
    if goal not in ("swing", "long"):
        raise ApiError(400, "goal должен быть swing или long")

    peers_raw = (params.get("peers") or "").strip()
    if peers_raw:
        peers = [p.strip().upper() for p in peers_raw.split(",") if p.strip()]
        bad = [p for p in peers if not TICKER_RE.match(p)]
        if bad or len(peers) > 10:
            raise ApiError(400, "peers: до 10 тикеров через запятую")
    else:
        peers = _load_json(peers_file).get(t) or DEFAULT_PEERS.get(t, [])

    halal = (params.get("halal") or "").strip() or None
    if halal not in (None, "compliant", "non_compliant"):
        raise ApiError(400, "halal должен быть compliant или non_compliant")
    if halal is None:
        halal = {k.upper(): v for k, v in _load_json(halal_file).items()}.get(t)

    return {
        "ticker": t,
        "goal": goal,
        "capital": _num(params, "capital", 12_000_000, 10_000, 1e12),
        "usd_kzt": _num(params, "usd_kzt", None, 1, 100_000),
        "peers": tuple(peers),
        "halal": halal,
        "demo": (params.get("demo") or "") in ("1", "true", "yes"),
    }


# ---------------------------------------------------------------- сборка ответа
def chart_payload(df: pd.DataFrame, days: int = CHART_DAYS) -> dict:
    s50 = sma(df["Close"], 50)
    s200 = sma(df["Close"], 200)
    tail = df.tail(days)
    r = lambda x: None if pd.isna(x) else round(float(x), 2)
    return {
        "candles": [
            {"t": idx.strftime("%Y-%m-%d"), "o": r(row.Open), "h": r(row.High), "l": r(row.Low),
             "c": r(row.Close), "v": int(row.Volume) if not pd.isna(row.Volume) else 0}
            for idx, row in tail.iterrows()
        ],
        "sma50": [r(x) for x in s50.tail(days)],
        "sma200": [r(x) for x in s200.tail(days)],
    }


def result_payload(result, history: pd.DataFrame, settings: Settings, demo: bool) -> dict:
    d = result.to_dict()
    sections: dict[str, list] = {"market": [], "fundamental": [], "technical": []}
    for c in d.pop("checks"):
        sections[c["section"]].append(c)
    levels = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in d["levels"].items()}
    return {
        **{k: d[k] for k in ("ticker", "name", "price", "goal", "scores", "plan", "verdict", "fear_greed")},
        "levels": levels,
        "sections": sections,
        "summary": build_summary(result),
        "chart": chart_payload(history),
        "settings": {"capital_kzt": settings.capital_kzt, "max_position_pct": settings.max_position_pct,
                     "max_loss_pct": settings.max_loss_pct, "usd_kzt": settings.usd_kzt,
                     "fund_threshold": settings.fund_threshold, "tech_threshold": settings.tech_threshold},
        "demo": demo,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "disclaimer": "Не инвестиционная рекомендация.",
    }


class _HistoryOnce(DataProvider):
    """Обёртка: запоминает свечи, чтобы не скачивать их второй раз для графика."""

    def __init__(self, inner: DataProvider):
        self.inner, self.last_history = inner, None

    def fundamentals(self, t): return self.inner.fundamentals(t)
    def halal_status(self, t): return self.inner.halal_status(t)

    def history(self, t):
        self.last_history = self.inner.history(t)
        return self.last_history

    def market(self, tickers):
        return _cached(("market", tickers, type(self.inner).__name__), CACHE_TTL,
                       lambda: self.inner.market(tickers))


def make_provider(p: dict) -> DataProvider:
    if p["demo"]:
        from .data.demo import DemoProvider
        return DemoProvider()
    from .data.halal import ManualHalal
    from .data.yahoo import YahooProvider
    halal = ManualHalal({p["ticker"]: p["halal"]}) if p["halal"] else None
    return YahooProvider(halal=halal, peers={p["ticker"]: list(p["peers"])})


def build_payload(p: dict, provider_factory=make_provider) -> dict:
    settings = Settings(goal=p["goal"], capital_kzt=p["capital"], usd_kzt=p["usd_kzt"])

    def build():
        provider = _HistoryOnce(provider_factory(p))
        try:
            result = analyze(p["ticker"], provider, settings)
        except ValueError as e:
            raise ApiError(404, f"Нет данных по {p['ticker']}: {e}")
        except ImportError as e:
            raise ApiError(500, str(e))
        except Exception as e:  # сеть, Yahoo, неожиданный формат
            raise ApiError(502, f"Не удалось получить данные по {p['ticker']}: {type(e).__name__}: {e}")
        return result_payload(result, provider.last_history, settings, p["demo"])

    key = tuple(sorted(p.items()))
    return _cached(("analyze",) + key, CACHE_TTL, build)


def handle(ticker: str, params: Mapping[str, str], halal_file=None, peers_file=None,
           provider_factory=make_provider) -> tuple[int, dict]:
    """Точка входа для веб-сервера: возвращает (HTTP-статус, JSON-словарь)."""
    try:
        p = parse_params(ticker, params, halal_file, peers_file)
        return 200, build_payload(p, provider_factory)
    except ApiError as e:
        return e.status, {"error": e.message}
