"""1. Фильтр рынка: SPY и QQQ растут, VIXY падает (+ индекс страха и жадности для информации)."""
from __future__ import annotations

import pandas as pd

from ..config import Settings
from ..indicators import sma
from ..models import Check, MarketData, Status

P, H, F, NA = Status.PASS, Status.PARTIAL, Status.FAIL, Status.NA
SEC = "market"


def _index_up(df: pd.DataFrame, s: Settings) -> tuple[bool | None, str]:
    c = df["Close"]
    f, sl = sma(c, s.sma_fast), sma(c, s.sma_slow)
    if len(c) < s.sma_slow + s.slope_window or pd.isna(sl.iloc[-1]):
        return None, "мало истории", ""
    ok = c.iloc[-1] > f.iloc[-1] and c.iloc[-1] > sl.iloc[-1] and f.iloc[-1] > f.iloc[-1 - s.slope_window]
    detail = (f"цена {c.iloc[-1]:.2f} · SMA 50 {f.iloc[-1]:.2f} · SMA 200 {sl.iloc[-1]:.2f} · "
              f"SMA 50 за 20 дн. {(f.iloc[-1] / f.iloc[-1 - s.slope_window] - 1) * 100:+.1f}%")
    return bool(ok), ("растёт" if ok else "не растёт"), detail


def _vix_down(df: pd.DataFrame, s: Settings) -> tuple[bool | None, str]:
    c = df["Close"]
    m20 = sma(c, 20)
    if len(c) < 21 + s.slope_window or pd.isna(m20.iloc[-1]):
        return None, "мало истории", ""
    ok = c.iloc[-1] < m20.iloc[-1] and c.iloc[-1] < c.iloc[-1 - s.slope_window]
    detail = (f"цена {c.iloc[-1]:.2f} · SMA 20 {m20.iloc[-1]:.2f} · "
              f"за 20 дн. {(c.iloc[-1] / c.iloc[-1 - s.slope_window] - 1) * 100:+.1f}%")
    return bool(ok), ("падает" if ok else "не падает"), detail


def fear_greed_label(v: float) -> str:
    return ("крайний страх" if v < 25 else "страх" if v < 45 else "нейтрально" if v <= 55
            else "жадность" if v <= 75 else "крайняя жадность")


def run(m: MarketData | None, s: Settings) -> tuple[list[Check], Status]:
    if m is None:
        c = Check("market", SEC, "Фильтр рынка", NA, "нет данных", "SPY ↑ · QQQ ↑ · VIXY ↓")
        return [c], NA
    checks, oks = [], []
    for t in s.market_tickers:
        df = m.history.get(t)
        is_vix = t.upper().startswith("VIX")
        rule = "ниже SMA 20 и ниже, чем 20 дней назад" if is_vix else "выше SMA 50 и 200, SMA 50 растёт"
        if df is None or df.empty:
            checks.append(Check(f"mkt_{t.lower()}", SEC, t, NA, "нет данных", rule))
            continue
        ok, txt, detail = (_vix_down if is_vix else _index_up)(df, s)
        if ok is not None:
            oks.append(ok)
        st = NA if ok is None else P if ok else F
        checks.append(Check(f"mkt_{t.lower()}", SEC, t, st, txt, rule, detail))
    n = sum(oks)
    overall = NA if not oks else P if n == len(s.market_tickers) else H if n == len(s.market_tickers) - 1 else F
    fg_rule = "< 25 — хорошо для покупок, > 75 — рынок перегрет"
    if m.fear_greed is not None:
        checks.append(Check("fear_greed", SEC, "Страх / жадность", NA, f"{m.fear_greed:.0f} · {fear_greed_label(m.fear_greed)}",
                            fg_rule, "Для информации, в балл не входит"))
    else:
        checks.append(Check("fear_greed", SEC, "Страх / жадность", NA, "не загрузился", fg_rule,
                            "CNN не ответил — посмотри вручную на cnn.com/markets/fear-and-greed"))
    return checks, overall
