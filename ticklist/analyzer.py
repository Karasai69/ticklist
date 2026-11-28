"""Главная точка входа: собирает данные через провайдер и прогоняет всю стратегию."""
from __future__ import annotations

from .config import Settings
from .data.base import DataProvider
from .models import AnalysisResult, Status, Verdict
from .rules import fundamental, market, technical
from .strategy import build_plan, decide, score

PLAN_VERDICTS = {"BUY", "WAIT_MARKET", "WAIT_ENTRY", "WAIT_RR", "CHECK_HALAL"}


def _date(df, i: int) -> str:
    return df.index[i].strftime("%Y-%m-%d")


def analyze(ticker: str, provider: DataProvider, settings: Settings | None = None) -> AnalysisResult:
    s = settings or Settings()
    ticker = ticker.upper().strip()

    f = provider.fundamentals(ticker)
    halal = provider.halal_status(ticker)
    history = provider.history(ticker)
    if history is None or len(history) < 60:
        raise ValueError(f"Недостаточно истории цен для {ticker}")
    if f.price is None:
        f.price = float(history["Close"].iloc[-1])
    if f.pe is None and f.eps_comparable and f.eps_annual and f.eps_annual[-1] and f.eps_annual[-1] > 0:
        f.pe = f.price / f.eps_annual[-1]        # запасной P/E по последнему годовому EPS

    fund_checks = fundamental.run(f, halal, s)
    tech_checks, tech = technical.run(history, s)
    market_data = provider.market(s.market_tickers)
    market_checks, market_status = market.run(market_data, s)

    fs = score([c for c in fund_checks if c.id != "halal"])
    ts = score(tech_checks)
    wf, wt = s.weights.get(s.goal, (0.5, 0.5))
    total = round(fs * wf + ts * wt, 4) if fs is not None and ts is not None else None

    verdict = decide(fund_checks, tech_checks, tech, market_status, s)
    # План показываем, только когда есть что покупать или ждать. При «Пропустить»,
    # «Не подходит» и «Тренд не тот» план с уровнями только вводит в заблуждение.
    plan = build_plan(tech, tech_checks, f, s) if verdict.code in PLAN_VERDICTS else None

    # Два строгих условия перед «Покупать»:
    if verdict.code == "BUY" and s.halal_is_stop and fund_checks[0].status != Status.PASS:
        # халяльность — приоритет: без подтверждённого статуса покупку не разрешаем
        verdict = Verdict("CHECK_HALAL", "Сначала проверь халяльность",
                          f"Сигнал на покупку есть, но статус халяльности {ticker} неизвестен. "
                          "Проверь на Zoya и добавь акцию в backend/data/halal.json.")
    elif verdict.code == "BUY" and plan and plan.reward_risk < s.min_reward_risk:
        verdict = Verdict("WAIT_RR", "Ждать: невыгодная сделка",
                          f"Прибыль/риск {plan.reward_risk:.1f} : 1 — меньше {s.min_reward_risk:g} : 1. "
                          "Жди вход ближе к поддержке или цель выше.")

    return AnalysisResult(
        ticker=ticker, name=f.name or ticker, price=round(tech.close, 2), goal=s.goal,
        checks=market_checks + fund_checks + tech_checks,
        scores={"fundamental": fs, "technical": ts, "total": total,
                "market": None if market_status == Status.NA else market_status.points},
        levels={"sma_fast": tech.sma_fast, "sma_slow": tech.sma_slow, "rsi": tech.rsi,
                "phase": tech.phase, "support": tech.support, "resistance": tech.resistance,
                "base_top": tech.base.top if tech.base else None,
                "base_bottom": tech.base.bottom if tech.base else None,
                "base_start": _date(history, tech.base.start) if tech.base else None,
                "base_end": _date(history, tech.base.end) if tech.base else None},
        plan=plan, verdict=verdict,
        fear_greed=market_data.fear_greed if market_data else None,
    )
