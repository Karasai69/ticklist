"""Пороги и настройки стратегии.

Все числа из финальной стратегии собраны здесь, чтобы их можно было менять
без правки логики (позже — из интерфейса «Настройки правил»).
"""
from dataclasses import dataclass, field

# Средний P/E по секторам США (таблица автора видео; Basic Materials — наше дополнение).
# Ключи — названия секторов в формате Yahoo Finance.
SECTOR_PE: dict[str, tuple[float, float]] = {
    "Technology": (25, 40),
    "Consumer Cyclical": (25, 35),       # Consumer Discretionary
    "Healthcare": (20, 30),
    "Financial Services": (10, 18),
    "Energy": (10, 20),
    "Industrials": (18, 30),
    "Consumer Defensive": (18, 25),      # Consumer Staples
    "Communication Services": (15, 25),
    "Real Estate": (25, 40),             # REITs
    "Utilities": (20, 25),
    "Basic Materials": (12, 20),
}
DEFAULT_PE_RANGE = (15, 25)

# Запасной сектор для популярных тикеров — когда Yahoo не отдаёт сводку по компании.
SECTOR_FALLBACK: dict[str, str] = {
    **{t: "Technology" for t in ("AAPL", "MSFT", "NVDA", "AMD", "AVGO", "INTC", "QCOM", "MRVL", "ORCL", "ADBE", "CRM", "DELL", "HPQ", "SONY")},
    **{t: "Communication Services" for t in ("GOOGL", "GOOG", "META", "NFLX", "SNAP", "PINS")},
    **{t: "Consumer Cyclical" for t in ("AMZN", "TSLA", "GM", "F", "TM", "BABA", "RIVN", "LCID", "SHOP")},
    **{t: "Consumer Defensive" for t in ("WMT", "COST", "KO", "PEP")},
    **{t: "Financial Services" for t in ("JPM", "BAC", "V", "MA")},
    **{t: "Energy" for t in ("KAP.IL", "CCJ", "UEC", "NXE", "DNN", "UUUU")},     # уран
}

# Валюта отчётности, когда Yahoo её не сообщает (нужна, чтобы пересчитать EPS в валюту цены).
FIN_CURRENCY_FALLBACK: dict[str, str] = {"KAP.IL": "KZT"}

# Для банков и страховых Current Ratio и Debt/Equity не применяются.
NO_BALANCE_CHECK_SECTORS = {"Financial Services"}


@dataclass
class Settings:
    # --- Ввод пользователя ---
    goal: str = "swing"                  # "swing" | "long"
    capital_kzt: float = 12_000_000
    max_loss_pct: float = 0.07           # максимальный убыток на сделку
    max_position_pct: float = 0.15       # не больше 15% капитала в одну акцию
    usd_kzt: float | None = None         # курс для расчёта числа акций (необязателен)

    # --- I. Фундаментал ---
    halal_is_stop: bool = True
    eps_growth_min: float = 0.10
    roe_pass: float = 0.20
    roe_partial: float = 0.15
    current_ratio_pass: float = 1.5
    current_ratio_partial: float = 1.0
    de_pass: float = 0.30                # строго: всё, что >= 0.30, — «нет»
    margin_band: float = 0.10            # ±10% от медианы конкурентов = «частично»
    insider_big_sale_pct: float = 0.20   # CEO/CFO продал > 20% пакета = «нет»
    analyst_buy_max: float = 2.5         # recommendationMean (1 = Strong Buy, 5 = Sell)
    analyst_sell_min: float = 3.5

    # --- 1. Фильтр рынка ---
    market_tickers: tuple[str, ...] = ("SPY", "QQQ", "VIXY")

    # --- II. Техника ---
    sma_fast: int = 50
    sma_slow: int = 200
    slope_window: int = 20               # за сколько дней смотрим наклон SMA 200
    slope_flat: float = 0.005            # |изменение SMA 200| < 0.5% за 20 дней = «плоская»
    prior_trend_window: int = 120
    base_min_days: int = 25              # ~5 недель
    base_max_width: float = 0.20         # коридор не шире 20%
    base_prior_rise: float = 0.10        # перед базой нужен рост >= 10% за ~3 месяца
    breakout_lookback: int = 5
    breakout_volume_mult: float = 1.5
    breakout_max_extension: float = 0.05
    pullback_pass: float = 0.05
    pullback_partial: float = 0.15
    rsi_period: int = 14

    # --- III. Стратегия ---
    stop_below_support: float = 0.025    # стоп на 2–3% ниже поддержки
    swing_target_pct: float = 0.08       # ориентир свинга, если сопротивления выше нет
    min_reward_risk: float = 2.0

    # --- Вердикт ---
    fund_threshold: float = 0.70
    tech_threshold: float = 0.60
    weights: dict[str, tuple[float, float]] = field(
        default_factory=lambda: {"long": (0.7, 0.3), "swing": (0.3, 0.7)}
    )
