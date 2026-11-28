"""III. Стратегия: точка входа, стоп, цель, размер позиции, баллы и вердикт."""
from __future__ import annotations

import math

from .config import Settings
from .models import Check, Fundamentals, Status, TradePlan, Verdict
from .rules.technical import TechContext


def score(checks: list[Check]) -> float | None:
    pts = [c.status.points for c in checks if c.status.points is not None]
    return round(sum(pts) / len(pts), 4) if pts else None


def _status(checks: list[Check], cid: str) -> Status | None:
    return next((c.status for c in checks if c.id == cid), None)


def build_plan(tech: TechContext, checks: list[Check], f: Fundamentals, s: Settings) -> TradePlan | None:
    b = tech.base
    a_ok = _status(checks, "entry_breakout") == Status.PASS
    b_ok = _status(checks, "entry_pullback") == Status.PASS
    warnings: list[str] = []

    if a_ok and b:
        mode, entry = "breakout", tech.close
        stop = (b.top + b.bottom) / 2                     # под серединой базы
    elif tech.support:
        mode = "pullback" if b_ok else "watch"
        entry = tech.close if b_ok else tech.support
        stop = tech.support * (1 - s.stop_below_support)  # на 2–3% ниже поддержки
    else:
        return None

    floor = entry * (1 - s.max_loss_pct)
    if stop < floor:
        stop = floor
        warnings.append(f"Стоп поднят до лимита убытка {s.max_loss_pct * 100:.0f}%")

    # Цель: свинг — ближайшее сопротивление выше входа, иначе +8%; долгосрок — цель аналитиков.
    target = None
    if s.goal == "long" and f.target_price and f.target_price > entry:
        target = f.target_price
    if target is None:
        candidates = [x for x in (tech.resistance, tech.high_52w) if x and x > entry * 1.01]
        target = min(candidates) if candidates else entry * (1 + s.swing_target_pct)

    risk_ps = entry - stop
    rr = (target - entry) / risk_ps if risk_ps > 0 else 0.0
    if rr < s.min_reward_risk:
        warnings.append(f"Прибыль/риск {rr:.1f} : 1 — меньше {s.min_reward_risk:g} : 1")

    position = s.capital_kzt * s.max_position_pct
    shares = None
    if s.usd_kzt:
        shares = math.floor(position / s.usd_kzt / entry)
    return TradePlan(
        mode=mode, entry=round(entry, 2), stop=round(stop, 2), target=round(target, 2),
        reward_risk=round(rr, 2), position_kzt=round(position),
        risk_kzt=round(position * risk_ps / entry), profit_kzt=round(position * (target - entry) / entry),
        shares=shares, warnings=warnings,
    )


def decide(fund: list[Check], tech_checks: list[Check], tech: TechContext,
           market: Status, s: Settings) -> Verdict:
    """Порядок проверок вердикта — первое совпадение и есть итог."""
    fs = score([c for c in fund if c.id != "halal"])
    halal = _status(fund, "halal")

    if s.halal_is_stop and halal == Status.FAIL:
        return Verdict("NOT_HALAL", "Не подходит", "Акция не проходит проверку на халяльность.")
    missing = [c.name for c in fund if c.id != "halal" and c.status == Status.NA and "Не применяется" not in c.detail]
    if len(missing) >= 3:
        return Verdict("NO_DATA", "Недостаточно данных",
                       "Источник не отдал часть показателей: " + ", ".join(missing) + ". Вердикт по неполным данным был бы неточным.")
    if fs is None or fs < s.fund_threshold:
        weak = [c.name for c in fund if c.status == Status.FAIL]
        why = f"Бизнес набрал {round((fs or 0) * 100)}% при пороге {s.fund_threshold * 100:.0f}%"
        return Verdict("SKIP_WEAK", "Пропустить", why + (". Не проходят: " + ", ".join(weak) if weak else "") + ".")
    below = tech.sma_slow is not None and tech.close < tech.sma_slow
    if tech.phase in (3, 4) or below:
        return Verdict("WAIT_TREND", "Ждать: тренд не тот",
                       "Хорошая компания, но акция не в фазе роста или ниже SMA 200.")
    entry_ok = Status.PASS in (_status(tech_checks, "entry_breakout"), _status(tech_checks, "entry_pullback"))
    if entry_ok:
        if market == Status.FAIL:
            return Verdict("WAIT_MARKET", "Ждать: рынок падает",
                           "Есть точка входа, но SPY/QQQ падают или VIXY растёт.")
        return Verdict("BUY", "Можно покупать", "Бизнес, тренд и точка входа проходят.")
    lvl = []
    if tech.base:
        lvl.append(f"пробой выше {tech.base.top:.2f}")
    if tech.support:
        lvl.append(f"откат к {tech.support:.2f}")
    return Verdict("WAIT_ENTRY", "Ждать точку входа",
                   "Хорошая компания в фазе роста. Сигнал: " + (" или ".join(lvl) or "нет уровней") + ".")
