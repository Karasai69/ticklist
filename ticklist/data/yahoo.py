"""Реальные данные через yfinance (неофициальная библиотека над Yahoo Finance).

Yahoo может ограничивать частые запросы, поэтому в веб-версии ответы нужно кэшировать
(например, на сутки в БД). Здесь — простой кэш в памяти на время жизни объекта.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache

import pandas as pd

from ..config import FIN_CURRENCY_FALLBACK, SECTOR_FALLBACK
from ..models import Fundamentals, InsiderTrade, MarketData
from .base import DataProvider
from .fear_greed import fetch_fear_greed
from .halal import HalalSource


def _yf():
    try:
        import yfinance as yf
    except ImportError as e:  # pragma: no cover
        raise ImportError("Установи yfinance: pip install yfinance") from e
    return yf


def _row(df: pd.DataFrame | None, names: tuple[str, ...]) -> list[float]:
    """Строка годового отчёта (от старых лет к новым)."""
    if df is None or df.empty:
        return []
    for n in names:
        if n in df.index:
            s = df.loc[n].dropna()
            return [float(v) for v in s.sort_index().tolist()]
    return []


ROLE_KEYS = {"CHIEF EXECUTIVE": "CEO", "CEO": "CEO", "CHIEF FINANCIAL": "CFO", "CFO": "CFO"}


def _role(position: str) -> str:
    p = (position or "").upper()
    for k, v in ROLE_KEYS.items():
        if k in p:
            return v
    return position or "Insider"


def _num(x) -> float:
    try:
        v = float(x)
        return 0.0 if v != v else v      # NaN -> 0
    except (TypeError, ValueError):
        return 0.0


def parse_insiders(tx: pd.DataFrame | None, roster: pd.DataFrame | None, since) -> list[InsiderTrade]:
    """Сделки инсайдеров за период, сгруппированные по человеку.

    Продажа сразу после вестинга (RSU) — это обычно оплата налогов и плановая продажа:
    человек получил 100 акций и продал 60 — его пакет вырос. Поэтому считаем ЧИСТУЮ продажу:
    продано − получено (Award/Grant/Exercise или строка с пустым Text без суммы — так Yahoo
    показывает вестинг) и делим на пакет до неё. Подарки не считаем.
    """
    if tx is None or tx.empty:
        return []
    owned: dict[str, float] = {}
    if roster is not None and not roster.empty and "Name" in roster:
        cols = [c for c in roster.columns if "Owned" in c]     # Directly + Indirectly (трасты)
        for _, r in roster.iterrows():
            owned[str(r["Name"]).upper()] = sum(_num(r.get(c)) for c in cols)

    people: dict[str, dict] = {}
    buys: list[InsiderTrade] = []
    for _, r in tx.iterrows():
        date = pd.to_datetime(r.get("Start Date"), utc=True, errors="coerce")
        if pd.isna(date) or date < since:
            continue
        raw = r.get("Text")
        text = "" if raw is None or (isinstance(raw, float) and raw != raw) else str(raw).lower().strip()
        name = str(r.get("Insider", "")).upper()
        role = _role(str(r.get("Position", "")))
        shares = _num(r.get("Shares"))
        p = people.setdefault(name, {"role": role, "sold": 0.0, "got": 0.0})
        if "purchase" in text:
            buys.append(InsiderTrade(role, True, None, name, shares))
        elif "sale" in text:
            p["sold"] += shares
        elif any(k in text for k in ("award", "grant", "exercise", "conversion")):
            p["got"] += shares
        elif not text and pd.isna(r.get("Value")):
            # Так Yahoo отдаёт вестинг RSU: пустой Text и нет суммы (проверено на AAPL, окт. 2026)
            p["got"] += shares

    trades = list(buys)
    for name, p in people.items():
        if p["sold"] <= 0:
            continue
        net = p["sold"] - p["got"]
        now = owned.get(name)
        pct = (max(net, 0) / (now + max(net, 0))) if now else None
        trades.append(InsiderTrade(p["role"], False, pct, name, p["sold"]))
    return trades


def _first(*values):
    return next((v for v in values if v is not None), None)


def _last(df, names: tuple[str, ...]) -> float | None:
    r = _row(df, names)
    return r[-1] if r else None


def ratios_from_statements(income, balance) -> dict[str, float | None]:
    """ROE, Current Ratio, Debt/Equity и чистая маржа из последнего годового отчёта."""
    ni = _last(income, ("Net Income", "Net Income Common Stockholders"))
    rev = _last(income, ("Total Revenue", "Operating Revenue"))
    eq = _last(balance, ("Stockholders Equity", "Common Stock Equity"))
    ca = _last(balance, ("Current Assets",))
    cl = _last(balance, ("Current Liabilities",))
    debt = _last(balance, ("Total Debt",))
    div = lambda a, b: a / b if a is not None and b else None
    return {
        "roe": div(ni, eq) if eq and eq > 0 else None,
        "current_ratio": div(ca, cl),
        "debt_to_equity": div(debt, eq),
        "net_margin": div(ni, rev),
    }


class YahooProvider(DataProvider):
    def __init__(self, halal: HalalSource | None = None, peers: dict[str, list[str]] | None = None,
                 with_fear_greed: bool = True):
        self.halal = halal
        self.peers = peers or {}
        self.with_fear_greed = with_fear_greed

    @lru_cache(maxsize=64)
    def _ticker(self, symbol: str):
        return _yf().Ticker(symbol)

    @lru_cache(maxsize=64)
    def _info(self, symbol: str) -> dict:
        try:
            return self._ticker(symbol).info or {}
        except Exception:
            return {}

    def history(self, ticker: str) -> pd.DataFrame:
        df = self._ticker(ticker).history(period="2y", interval="1d", auto_adjust=True)
        return df[["Open", "High", "Low", "Close", "Volume"]].dropna()

    def fundamentals(self, ticker: str) -> Fundamentals:
        t, info = self._ticker(ticker), self._info(ticker)
        de = info.get("debtToEquity")
        try:
            income, cash = t.income_stmt, t.cashflow
        except Exception:
            income = cash = None
        try:
            balance = t.balance_sheet
        except Exception:
            balance = None
        # С облачных серверов Yahoo часто не отдаёт сводку (.info), но отдаёт отчётность.
        # Поэтому всё, что можно, считаем из отчётности как запасной вариант.
        calc = ratios_from_statements(income, balance)
        eps = _row(income, ("Diluted EPS", "Basic EPS"))
        fcf = _row(cash, ("Free Cash Flow",))
        # Отчётность может быть в другой валюте, чем цена (Казатомпром: тенге и доллары).
        # Тогда EPS и FCF пересчитываем в валюту цены, иначе P/E получится бессмысленным.
        fin_cur = info.get("financialCurrency") or FIN_CURRENCY_FALLBACK.get(ticker)
        price_cur = info.get("currency") or self._price_currency(ticker)
        comparable = True
        if fin_cur and price_cur and fin_cur != price_cur:
            rate = self._fx(price_cur, fin_cur)
            if rate:
                eps = [e / rate for e in eps]
                fcf = [x / rate for x in fcf]
            else:
                comparable = False
        elif not fin_cur and "." in ticker:
            comparable = False          # иностранная бумага, валюта отчётности неизвестна
        peers = self.peers.get(ticker, [])
        return Fundamentals(
            ticker=ticker,
            name=info.get("longName") or info.get("shortName") or ticker,
            sector=info.get("sector") or SECTOR_FALLBACK.get(ticker, ""),
            price=info.get("currentPrice") or info.get("regularMarketPrice"),
            pe=info.get("trailingPE"),
            eps_annual=eps,
            eps_comparable=comparable,
            roe=_first(info.get("returnOnEquity"), calc["roe"]),
            current_ratio=_first(info.get("currentRatio"), calc["current_ratio"]),
            debt_to_equity=_first(de / 100 if de is not None else None, calc["debt_to_equity"]),  # Yahoo: в процентах
            net_margin=_first(info.get("profitMargins"), calc["net_margin"]),
            peer_net_margins=[self._margin(p) for p in peers],
            fcf_annual=fcf,
            insider_trades=self._insiders(ticker),
            recommendation_mean=info.get("recommendationMean"),
            target_price=info.get("targetMeanPrice"),
        )

    def _price_currency(self, symbol: str) -> str | None:
        t = self._ticker(symbol)
        for get in (lambda: t.history_metadata.get("currency"), lambda: t.fast_info["currency"]):
            try:
                cur = get()
                if cur:
                    return str(cur)
            except Exception:
                continue
        return None

    @lru_cache(maxsize=32)
    def _fx(self, price_cur: str, fin_cur: str) -> float | None:
        """Сколько единиц валюты отчётности в одной единице валюты цены (USD -> KZT ≈ 500)."""
        for sym in (f"{price_cur}{fin_cur}=X", f"{fin_cur}=X" if price_cur == "USD" else None):
            if not sym:
                continue
            try:
                h = self._ticker(sym).history(period="5d")
                if len(h):
                    return float(h["Close"].iloc[-1])
            except Exception:
                continue
        return None

    def _margin(self, symbol: str) -> float | None:
        m = self._info(symbol).get("profitMargins")
        if m is not None:
            return m
        try:
            return ratios_from_statements(self._ticker(symbol).income_stmt, None)["net_margin"]
        except Exception:
            return None

    def _insiders(self, ticker: str) -> list[InsiderTrade] | None:
        try:
            tx = self._ticker(ticker).insider_transactions
            roster = self._ticker(ticker).insider_roster_holders
        except Exception:
            return None
        return parse_insiders(tx, roster, datetime.now(timezone.utc) - timedelta(days=183))

    def halal_status(self, ticker: str) -> str | None:
        return self.halal.status(ticker) if self.halal else None

    def market(self, tickers: tuple[str, ...]) -> MarketData | None:
        hist = {}
        for t in tickers:
            try:
                hist[t] = self.history(t)
            except Exception:
                pass
        fg = fetch_fear_greed() if self.with_fear_greed else None
        return MarketData(hist, fg) if hist else None
