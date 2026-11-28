"""Короткий вывод по акции человеческим языком (по правилам, без AI и без ключей)."""
from __future__ import annotations

from .models import AnalysisResult, Status

PHASES = {1: "накопления", 2: "роста", 3: "боковика после роста", 4: "падения"}


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{round(x * 100)}%"


def _names(checks, status: Status, limit: int = 4) -> str:
    return ", ".join([c.name for c in checks if c.status == status and c.id != "halal"][:limit])


def build_summary(r: AnalysisResult) -> list[str]:
    """Возвращает 3–5 коротких предложений: бизнес, слабые места, техника, что делать."""
    fund = r.by_section("fundamental")
    out = [f"Бизнес {_pct(r.scores['fundamental'])}, техника {_pct(r.scores['technical'])}."]

    strong = _names(fund, Status.PASS)
    weak = _names(fund, Status.FAIL)
    if strong:
        out.append(f"Сильные стороны: {strong}.")
    if weak:
        out.append(f"Не проходят: {weak}.")

    lv = r.levels
    if lv.get("phase"):
        s = f"Акция в фазе {PHASES[lv['phase']]}"
        if lv.get("base_top"):
            s += f", база {lv['base_bottom']:.2f}–{lv['base_top']:.2f}"
        out.append(s + ".")

    p, code = r.plan, r.verdict.code
    if code == "BUY" and p:
        out.append(f"План: вход {p.entry:.2f}, стоп {p.stop:.2f}, цель {p.target:.2f}, "
                   f"прибыль/риск {p.reward_risk:.1f} : 1.")
    elif code == "WAIT_ENTRY" and p:
        parts = []
        if lv.get("base_top"):
            parts.append(f"закрытие выше {lv['base_top']:.2f} с объёмом")
        if lv.get("support"):
            parts.append(f"откат к {lv['support']:.2f}")
        out.append("Сигнал появится, когда будет " + " или ".join(parts) + ".")
    elif code == "WAIT_MARKET":
        out.append("Точка входа есть, но рынок падает — жди, пока SPY и QQQ вернутся выше SMA 50.")
    elif code == "WAIT_TREND":
        out.append("Жди, пока цена вернётся выше SMA 200 и начнётся фаза роста.")
    elif code == "SKIP_WEAK":
        out.append("Итог: пропустить — бизнес не проходит порог.")
    else:
        out.append(r.verdict.reason)
    return out
