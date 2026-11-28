"""II. Технический анализ — фаза, тренд, база и две точки входа (пробой / откат)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ..config import Settings
from ..indicators import Base, find_base, pct_change_over, rsi, sma, updown_volume_ratio
from ..models import Check, Status

P, H, F, NA = Status.PASS, Status.PARTIAL, Status.FAIL, Status.NA
SEC = "technical"
PHASE_NAMES = {1: "Накопление", 2: "Рост", 3: "Стоит на месте", 4: "Падение"}


@dataclass
class TechContext:
    close: float
    sma_fast: float | None
    sma_slow: float | None
    slope_slow: float | None
    prior_trend: float | None
    rsi: float | None
    phase: int | None
    base: Base | None
    breakout_days_ago: int | None      # закрытие выше верха базы N дней назад
    breakout_volume_mult: float | None
    support: float | None
    resistance: float | None
    high_52w: float


def build_context(df: pd.DataFrame, s: Settings) -> TechContext:
    close_s = df["Close"]
    close = float(close_s.iloc[-1])
    fast = sma(close_s, s.sma_fast)
    slow = sma(close_s, s.sma_slow)
    f_last = None if pd.isna(fast.iloc[-1]) else float(fast.iloc[-1])
    s_last = None if pd.isna(slow.iloc[-1]) else float(slow.iloc[-1])
    slope = pct_change_over(slow, s.slope_window)
    prior = pct_change_over(slow, s.prior_trend_window, end_offset=s.slope_window)
    r = rsi(close_s, s.rsi_period)
    rsi_last = None if len(close_s) <= s.rsi_period else float(r.iloc[-1])

    # Фаза (по SMA 200 и цене; см. README)
    phase = None
    if s_last is not None and slope is not None:
        if close > s_last and slope > s.slope_flat:
            phase = 2
        elif close < s_last and slope < -s.slope_flat:
            phase = 4
        else:
            phase = 3 if (prior or 0) > 0 else 1

    # База и пробой: сначала ищем базу, закончившуюся 1..5 дней назад и пробитую вверх.
    kw = dict(min_days=s.base_min_days, max_width=s.base_max_width, prior_rise=s.base_prior_rise)
    base, breakout_ago, vol_mult = None, None, None
    avg_vol = df["Volume"].rolling(50, min_periods=20).mean()
    for e in range(1, s.breakout_lookback + 1):
        b = find_base(df, end_offset=e, **kw)
        if b is None:
            continue
        after = close_s.iloc[b.end + 1:]
        above = after[after > b.top]
        if not above.empty:
            day = df.index.get_loc(above.index[0])
            base, breakout_ago = b, len(df) - 1 - day
            ref = avg_vol.iloc[day - 1] if day > 0 else None
            vol_mult = float(df["Volume"].iloc[day] / ref) if ref and ref > 0 else None
            break
    if base is None:
        base = find_base(df, end_offset=0, **kw)

    tail = df.tail(60)
    support = base.bottom if base else float(tail["Low"].min())
    resistance = base.top if base else float(tail["High"].max())
    return TechContext(close, f_last, s_last, slope, prior, rsi_last, phase, base, breakout_ago,
                       vol_mult, support, resistance, float(df["High"].tail(252).max()))


def check_phase(c: TechContext) -> Check:
    rule = "покупаем только в фазе 2"
    if c.phase is None:
        return Check("phase", SEC, "Фаза", NA, "мало истории", rule, "Нужно ≥ 220 дней свечей")
    st = P if c.phase == 2 else H if c.phase == 1 else F
    return Check("phase", SEC, "Фаза", st, f"{c.phase} · {PHASE_NAMES[c.phase]}", rule,
                 f"SMA 200 за 20 дней: {c.slope_slow * 100:+.1f}%")


def check_sma(c: TechContext) -> Check:
    rule = "цена выше SMA 50 и SMA 200"
    if c.sma_slow is None or c.sma_fast is None:
        return Check("sma_trend", SEC, "Тренд по SMA", NA, "мало истории", rule)
    value = f"{c.close:.2f} / {c.sma_fast:.2f} / {c.sma_slow:.2f}"
    if c.close > c.sma_fast and c.close > c.sma_slow:
        st = P
    elif c.close > c.sma_slow:
        st = H
    else:
        st = F
    return Check("sma_trend", SEC, "Тренд по SMA", st, value, rule, "цена / SMA 50 / SMA 200")


def check_base(c: TechContext, s: Settings) -> Check:
    rule = f"≥ {s.base_min_days} дней боковика, коридор ≤ {s.base_max_width * 100:.0f}%"
    b = c.base
    if b is None:
        return Check("base", SEC, "База", F, "нет", rule, "Боковика после роста не найдено")
    value = f"{b.bottom:.2f}–{b.top:.2f}"
    detail = f"{b.days} дней, ширина {b.width * 100:.1f}%"
    if c.close < b.bottom:
        return Check("base", SEC, "База", F, value, rule, "Пробита вниз · " + detail)
    return Check("base", SEC, "База", P, value, rule, detail)


def check_breakout(c: TechContext, s: Settings) -> Check:
    rule = f"закрытие выше базы ≤ {s.breakout_lookback} дн. назад, объём ×{s.breakout_volume_mult}"
    b = c.base
    if b is None:
        return Check("entry_breakout", SEC, "Вход А · пробой", F, "нет базы", rule)
    if c.breakout_days_ago is not None:
        ext = c.close / b.top - 1
        vol_ok = (c.breakout_volume_mult or 0) >= s.breakout_volume_mult
        vol_txt = f"объём ×{c.breakout_volume_mult:.1f}" if c.breakout_volume_mult else "объём ?"
        detail = f"{c.breakout_days_ago} дн. назад, {vol_txt}, от верха базы {ext * 100:+.1f}%"
        if c.close < b.top:
            return Check("entry_breakout", SEC, "Вход А · пробой", F, "вернулась в базу", rule, detail)
        if not vol_ok:
            return Check("entry_breakout", SEC, "Вход А · пробой", H, "без объёма", rule, detail)
        if ext > s.breakout_max_extension:
            return Check("entry_breakout", SEC, "Вход А · пробой", H, "ушла далеко", rule, detail)
        return Check("entry_breakout", SEC, "Вход А · пробой", P, f"пробой {b.top:.2f}", rule, detail)
    gap = b.top / c.close - 1
    if c.close >= b.bottom and gap <= 0.03:
        return Check("entry_breakout", SEC, "Вход А · пробой", H, "у верха базы", rule,
                     f"Ждать закрытия выше {b.top:.2f}")
    return Check("entry_breakout", SEC, "Вход А · пробой", F, "нет", rule, f"Ждать закрытия выше {b.top:.2f}")


def check_pullback(c: TechContext, df: pd.DataFrame, s: Settings) -> Check:
    rule = f"≤ {s.pullback_pass * 100:.0f}% над поддержкой, объём на откате падает"
    sup = c.support
    if sup is None:
        return Check("entry_pullback", SEC, "Вход Б · откат", NA, "нет уровня", rule)
    dist = c.close / sup - 1
    value = f"{dist * 100:+.1f}% до {sup:.2f}"
    if dist < 0:
        return Check("entry_pullback", SEC, "Вход Б · откат", F, value, rule, "Поддержка пробита вниз")
    vol = df["Volume"]
    vol_falling = vol.tail(5).mean() < vol.iloc[-25:-5].mean()
    if dist <= s.pullback_pass:
        good = vol_falling or (c.rsi is not None and c.rsi <= 40)
        detail = "объём падает" if vol_falling else "объём не падает"
        return Check("entry_pullback", SEC, "Вход Б · откат", P if good else H, value, rule, detail)
    if dist <= s.pullback_partial:
        return Check("entry_pullback", SEC, "Вход Б · откат", H, value, rule, f"Ждать отката к {sup:.2f}")
    return Check("entry_pullback", SEC, "Вход Б · откат", F, value, rule, "Далеко от поддержки")


def check_rsi(c: TechContext) -> Check:
    rule = "≈ 30 — дёшево, > 70 — дорого"
    if c.rsi is None:
        return Check("rsi", SEC, "RSI 14", NA, "нет", rule)
    st = P if c.rsi <= 35 else H if c.rsi <= 70 else F
    detail = "Перегрето — не догонять" if c.rsi > 80 else ""
    return Check("rsi", SEC, "RSI 14", st, f"{c.rsi:.0f}", rule, detail)


def check_volume(df: pd.DataFrame) -> Check:
    rule = "на росте объём выше, чем на падении (20 дней)"
    ratio = updown_volume_ratio(df, 20)
    if ratio is None:
        return Check("volume", SEC, "Объём", NA, "нет", rule)
    st = P if ratio > 1.1 else H if ratio >= 0.9 else F
    return Check("volume", SEC, "Объём", st, f"×{ratio:.2f}", rule, "рост / падение")


def run(df: pd.DataFrame, s: Settings) -> tuple[list[Check], TechContext]:
    c = build_context(df, s)
    checks = [
        check_phase(c),
        check_sma(c),
        check_base(c, s),
        check_breakout(c, s),
        check_pullback(c, df, s),
        check_rsi(c),
        check_volume(df),
    ]
    return checks, c
