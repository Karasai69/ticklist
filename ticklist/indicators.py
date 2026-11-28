"""Технические индикаторы на дневных свечах (DataFrame с колонками Open High Low Close Volume)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


def sma(series: pd.Series, n: int) -> pd.Series:
    return series.rolling(n, min_periods=n).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """RSI по Уайлдеру."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.fillna(100.0)  # нет падений — RSI 100


def pct_change_over(series: pd.Series, days: int, end_offset: int = 0) -> float | None:
    """Изменение значения за `days` дней, заканчивая `end_offset` дней назад."""
    s = series.dropna()
    if len(s) < days + end_offset + 1:
        return None
    end = s.iloc[-1 - end_offset]
    start = s.iloc[-1 - end_offset - days]
    return float(end / start - 1)


@dataclass
class Base:
    start: int          # позиционный индекс первой свечи базы
    end: int            # позиционный индекс последней свечи базы (включительно)
    top: float
    bottom: float

    @property
    def width(self) -> float:
        return self.top / self.bottom - 1

    @property
    def days(self) -> int:
        return self.end - self.start + 1


def find_base(df: pd.DataFrame, end_offset: int, min_days: int, max_width: float,
              prior_rise: float, prior_window: int = 60) -> Base | None:
    """Самая длинная база (боковик), заканчивающаяся `end_offset` дней назад.

    База = минимум `min_days` свечей, коридор (макс. High / мин. Low - 1) не шире `max_width`,
    а до начала базы акция выросла хотя бы на `prior_rise` за `prior_window` дней.
    """
    n = len(df)
    end = n - 1 - end_offset
    if end - min_days + 1 < 0:
        return None
    high = df["High"].to_numpy()
    low = df["Low"].to_numpy()
    close = df["Close"].to_numpy()

    best: Base | None = None
    top, bottom = -np.inf, np.inf
    for start in range(end, -1, -1):
        top = max(top, high[start])
        bottom = min(bottom, low[start])
        if top / bottom - 1 > max_width:
            break
        length = end - start + 1
        if length >= min_days:
            best = Base(start, end, float(top), float(bottom))
    if best is None:
        return None
    # Подъём до базы не считается базой: база начинается там, где цена впервые
    # дошла до её верха (в пределах 3%). Иначе «поддержка» уедет вниз, в зону роста.
    first_top = next(i for i in range(best.start, end + 1) if high[i] >= best.top * 0.97)
    if end - first_top + 1 < min_days:
        return None
    best = Base(first_top, end, float(high[first_top:end + 1].max()), float(low[first_top:end + 1].min()))
    pre = best.start - prior_window
    if pre < 0 or close[best.start] < close[pre] * (1 + prior_rise):
        return None
    return best


def updown_volume_ratio(df: pd.DataFrame, days: int = 20) -> float | None:
    """Средний объём в дни роста / средний объём в дни падения за последние `days` дней."""
    tail = df.tail(days + 1)
    chg = tail["Close"].diff().iloc[1:]
    vol = tail["Volume"].iloc[1:]
    up, down = vol[chg > 0], vol[chg < 0]
    if up.empty or down.empty:
        return None
    return float(up.mean() / down.mean())
