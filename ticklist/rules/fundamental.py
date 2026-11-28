"""I. Фундаментальный анализ — 10 проверок качества бизнеса."""
from __future__ import annotations

from statistics import median

from ..config import DEFAULT_PE_RANGE, NO_BALANCE_CHECK_SECTORS, SECTOR_PE, Settings
from ..models import Check, Fundamentals, Status

P, H, F, NA = Status.PASS, Status.PARTIAL, Status.FAIL, Status.NA
SEC = "fundamental"


def _years(n: int) -> str:
    return f"{n} " + ("год" if n % 10 == 1 and n % 100 != 11 else
                      "года" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "лет")


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def check_halal(halal: str | None) -> Check:
    rule = "Zoya: Shariah-compliant (стоп-фактор)"
    if halal == "compliant":
        return Check("halal", SEC, "Халяльность", P, "Pass", rule)
    if halal == "non_compliant":
        return Check("halal", SEC, "Халяльность", F, "Fail", rule, "Не халяль — дальше не анализируем")
    return Check("halal", SEC, "Халяльность", NA, "нет данных", rule, "Проверь вручную на Zoya")


def check_eps(f: Fundamentals, s: Settings) -> Check:
    rule = f"> {_pct(s.eps_growth_min)} в год без падений, 3–5 лет"
    eps = [e for e in f.eps_annual if e is not None][-5:]
    if len(eps) < 3:
        return Check("eps", SEC, "Рост EPS", NA, "мало данных", rule)
    first, last = eps[0], eps[-1]
    drops = sum(1 for a, b in zip(eps, eps[1:]) if b < a)
    if last <= 0:
        return Check("eps", SEC, "Рост EPS", F, f"EPS {last:.2f}", rule, "Компания в убытке")
    if first <= 0:
        return Check("eps", SEC, "Рост EPS", H, f"EPS {last:.2f}", rule, "Вышла из убытка — рост не посчитать")
    cagr = (last / first) ** (1 / (len(eps) - 1)) - 1
    value = f"{cagr * 100:+.1f}%/год"
    detail = f"{_years(len(eps))}, падений: {drops}"
    if cagr > s.eps_growth_min and drops == 0:
        st = P
    elif cagr >= 0 and drops <= 1:
        st = H
    else:
        st = F
    return Check("eps", SEC, "Рост EPS", st, value, rule, detail)


def check_pe(f: Fundamentals) -> Check:
    lo, hi = SECTOR_PE.get(f.sector, DEFAULT_PE_RANGE)
    mid = (lo + hi) / 2
    rule = f"{f.sector or 'сектор неизвестен'}: {lo}–{hi}, лучше ≤ {mid:g}"
    eps = [e for e in f.eps_annual if e is not None]
    if (f.pe is not None and f.pe <= 0) or (f.pe is None and eps and eps[-1] <= 0):
        return Check("pe", SEC, "P/E к сектору", F, "убыток", rule)
    if f.pe is None:
        return Check("pe", SEC, "P/E к сектору", NA, "нет данных", rule)
    if not f.sector:
        return Check("pe", SEC, "P/E к сектору", NA, f"{f.pe:.2f}", rule, "Сектор неизвестен — сравнить не с чем")
    st = P if f.pe <= mid else H if f.pe <= hi else F
    return Check("pe", SEC, "P/E к сектору", st, f"{f.pe:.2f}", rule)


def check_roe(f: Fundamentals, s: Settings) -> Check:
    rule = f"> {_pct(s.roe_pass)} (частично от {_pct(s.roe_partial)})"
    if f.roe is None:
        return Check("roe", SEC, "ROE", NA, "нет данных", rule)
    st = P if f.roe > s.roe_pass else H if f.roe >= s.roe_partial else F
    return Check("roe", SEC, "ROE", st, _pct(f.roe), rule)


def check_current_ratio(f: Fundamentals, s: Settings) -> Check:
    rule = f"> {s.current_ratio_pass} (частично от {s.current_ratio_partial})"
    if f.sector in NO_BALANCE_CHECK_SECTORS:
        return Check("current_ratio", SEC, "Current Ratio", NA, "–", rule, "Не применяется к банкам")
    if f.current_ratio is None:
        return Check("current_ratio", SEC, "Current Ratio", NA, "нет данных", rule)
    cr = f.current_ratio
    st = P if cr > s.current_ratio_pass else H if cr >= s.current_ratio_partial else F
    return Check("current_ratio", SEC, "Current Ratio", st, f"{cr:.2f}", rule)


def check_debt_equity(f: Fundamentals, s: Settings) -> Check:
    rule = f"< {s.de_pass} (строго)"
    if f.sector in NO_BALANCE_CHECK_SECTORS:
        return Check("debt_equity", SEC, "Debt / Equity", NA, "–", rule, "Не применяется к банкам")
    if f.debt_to_equity is None:
        return Check("debt_equity", SEC, "Debt / Equity", NA, "нет данных", rule)
    de = f.debt_to_equity
    if de < 0:
        return Check("debt_equity", SEC, "Debt / Equity", F, f"{de:.2f}", rule, "Отрицательный капитал")
    return Check("debt_equity", SEC, "Debt / Equity", P if de < s.de_pass else F, f"{de:.2f}", rule)


def check_net_margin(f: Fundamentals, s: Settings) -> Check:
    if f.net_margin is None:
        return Check("net_margin", SEC, "Чистая маржа", NA, "нет данных", "выше медианы конкурентов")
    peers = [m for m in f.peer_net_margins if m is not None]
    if len(peers) < 3:
        return Check("net_margin", SEC, "Чистая маржа", NA, _pct(f.net_margin),
                     "выше медианы конкурентов", "Нужно минимум 3 конкурента для сравнения")
    med = median(peers)
    rule = f"выше медианы конкурентов ≈ {_pct(med)}"
    if f.net_margin > med * (1 + s.margin_band):
        st = P
    elif f.net_margin >= med * (1 - s.margin_band):
        st = H
    else:
        st = F
    return Check("net_margin", SEC, "Чистая маржа", st, _pct(f.net_margin), rule, f"{len(peers)} конкурентов")


def check_fcf(f: Fundamentals) -> Check:
    rule = "положительный 3 года подряд"
    fcf = [x for x in f.fcf_annual if x is not None][-3:]
    if not fcf:
        return Check("fcf", SEC, "Free Cash Flow", NA, "нет данных", rule)
    last = fcf[-1]
    value = f"{last / 1e9:.1f} млрд $" if abs(last) >= 1e9 else f"{last / 1e6:.0f} млн $"
    if len(fcf) == 3 and all(x > 0 for x in fcf):
        st = P
    elif last > 0:
        st = H
    else:
        st = F
    return Check("fcf", SEC, "Free Cash Flow", st, value, rule)


def check_insiders(f: Fundamentals, s: Settings) -> Check:
    rule = "покупки директоров за 6 месяцев"
    if f.insider_trades is None:
        return Check("insiders", SEC, "Инсайдеры", NA, "нет данных", rule)
    buys = [t for t in f.insider_trades if t.is_purchase]
    sales = [t for t in f.insider_trades if not t.is_purchase]
    big = [t for t in sales if t.role.upper() in ("CEO", "CFO")
           and (t.pct_of_holding or 0) > s.insider_big_sale_pct]
    def who(t):
        return f"{t.role} {t.name.title()}".strip() if t.name else t.role

    if big:
        t = big[0]
        return Check("insiders", SEC, "Инсайдеры", F, "крупная продажа", rule,
                     f"{who(t)}: чистая продажа {_pct(t.pct_of_holding)} пакета — проверь на OpenInsider")
    if buys:
        return Check("insiders", SEC, "Инсайдеры", P, f"{len(buys)} покупок", rule,
                     ", ".join(who(t) for t in buys[:3]))
    if sales:
        names = ", ".join(who(t) for t in sales[:3])
        return Check("insiders", SEC, "Инсайдеры", H, "только продажи", rule,
                     f"{names} — в основном после вестинга, это обычно плановые продажи")
    return Check("insiders", SEC, "Инсайдеры", H, "сделок нет", rule)


def check_analysts(f: Fundamentals, s: Settings) -> Check:
    rule = "Buy и целевая цена выше текущей"
    rm, tp, price = f.recommendation_mean, f.target_price, f.price
    if rm is None and tp is None:
        return Check("analysts", SEC, "Аналитики и новости", NA, "нет данных", rule)
    label = ("Strong Buy" if rm is not None and rm <= 1.5 else "Buy" if rm is not None and rm <= s.analyst_buy_max
             else "Sell" if rm is not None and rm >= s.analyst_sell_min else "Hold" if rm is not None else "—")
    upside = (tp / price - 1) if tp and price else None
    value = label + (f" · цель {upside * 100:+.0f}%" if upside is not None else "")
    negative_news = f.news_sentiment == "negative"
    if (rm is not None and rm >= s.analyst_sell_min) or (upside is not None and upside < 0):
        st = F
    elif rm is not None and rm <= s.analyst_buy_max and (upside or 0) > 0 and not negative_news:
        st = P
    else:
        st = H
    detail = {"positive": "новости позитивные", "mixed": "новости смешанные",
              "negative": "новости негативные"}.get(f.news_sentiment or "", "")
    return Check("analysts", SEC, "Аналитики и новости", st, value, rule, detail)


def run(f: Fundamentals, halal: str | None, s: Settings) -> list[Check]:
    return [
        check_halal(halal),
        check_eps(f, s),
        check_pe(f),
        check_roe(f, s),
        check_current_ratio(f, s),
        check_debt_equity(f, s),
        check_net_margin(f, s),
        check_fcf(f),
        check_insiders(f, s),
        check_analysts(f, s),
    ]
