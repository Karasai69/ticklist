"""Командная строка.

    python -m ticklist AAPL --demo
    python -m ticklist AAPL --goal long --capital 12000000 --usd-kzt 510 --halal compliant
    python -m ticklist AAPL --peers MSFT,GOOGL,META,AMZN,NVDA --json
"""
from __future__ import annotations

import argparse
import json
import sys

from . import Settings, analyze
from .models import AnalysisResult, Status

COLORS = {Status.PASS: "\033[32m", Status.PARTIAL: "\033[33m", Status.FAIL: "\033[31m", Status.NA: "\033[90m"}
RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
TITLES = {"market": "1. ФИЛЬТР РЫНКА", "fundamental": "I. БИЗНЕС", "technical": "II. ТЕХНИКА"}


def _pct(x):
    return "—" if x is None else f"{x * 100:.0f}%"


def render(r: AnalysisResult, color: bool = True) -> str:
    c = (lambda st: COLORS[st]) if color else (lambda st: "")
    rs, b, d = (RESET, BOLD, DIM) if color else ("", "", "")
    out = [f"\n{b}{r.ticker}{rs} · {r.name} · ${r.price:.2f} · цель: {'свинг' if r.goal == 'swing' else 'долгосрок'}"]
    for sec in ("market", "fundamental", "technical"):
        score = {"fundamental": r.scores["fundamental"], "technical": r.scores["technical"]}.get(sec)
        out.append(f"\n{b}{TITLES[sec]}{rs}" + (f"  {_pct(score)}" if score is not None else ""))
        for ch in r.by_section(sec):
            line = f"  {c(ch.status)}{ch.status.icon}{rs} {ch.name:<24} {ch.value:<26} {d}{ch.rule}{rs}"
            if ch.detail:
                line += f"\n    {d}{ch.detail}{rs}"
            out.append(line)
    p = r.plan
    if p:
        mode = {"breakout": "А · пробой", "pullback": "Б · откат", "watch": "наблюдать (уровни)"}[p.mode]
        out += [f"\n{b}III. ПЛАН · {mode}{rs}",
                f"  Вход {p.entry:.2f} · Стоп {p.stop:.2f} · Цель {p.target:.2f} · прибыль/риск {p.reward_risk:.1f} : 1",
                f"  Позиция {p.position_kzt:,.0f} ₸ · риск −{p.risk_kzt:,.0f} ₸ · прибыль +{p.profit_kzt:,.0f} ₸"
                .replace(",", " ") + (f" · {p.shares} акций" if p.shares is not None else "")]
        out += [f"  {COLORS[Status.PARTIAL] if color else ''}! {w}{rs}" for w in p.warnings]
    v = r.verdict
    vc = {"BUY": Status.PASS, "WAIT_ENTRY": Status.PARTIAL, "WAIT_TREND": Status.PARTIAL,
          "WAIT_MARKET": Status.PARTIAL}.get(v.code, Status.FAIL)
    out += [f"\n{b}ВЕРДИКТ: {c(vc)}{v.title}{rs}", f"  {v.reason}",
            f"\n{d}Не инвестиционная рекомендация.{rs}\n"]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ticklist", description="Анализ акции по чек-листу")
    ap.add_argument("ticker")
    ap.add_argument("--goal", choices=["swing", "long"], default="swing")
    ap.add_argument("--capital", type=float, default=12_000_000, help="капитал в тенге")
    ap.add_argument("--usd-kzt", type=float, help="курс доллара, чтобы посчитать число акций")
    ap.add_argument("--halal", choices=["compliant", "non_compliant"], help="статус халяльности вручную")
    ap.add_argument("--halal-file", help="JSON со статусами: {\"AAPL\": \"compliant\"}")
    ap.add_argument("--zoya-key", help="ключ Zoya API")
    ap.add_argument("--peers", help="конкуренты через запятую для сравнения маржи")
    ap.add_argument("--demo", action="store_true", help="демо-данные без интернета")
    ap.add_argument("--json", action="store_true", help="вывод в JSON")
    ap.add_argument("--no-color", action="store_true")
    a = ap.parse_args(argv)

    s = Settings(goal=a.goal, capital_kzt=a.capital, usd_kzt=a.usd_kzt)
    ticker = a.ticker.upper()
    if a.demo:
        from .data.demo import DemoProvider
        provider = DemoProvider()
    else:
        from .data.halal import ManualHalal, ZoyaHalal
        from .data.yahoo import YahooProvider
        halal = (ZoyaHalal(a.zoya_key) if a.zoya_key else
                 ManualHalal(a.halal_file) if a.halal_file else
                 ManualHalal({ticker: a.halal}) if a.halal else None)
        peers = {ticker: [p.strip().upper() for p in a.peers.split(",") if p.strip()]} if a.peers else None
        provider = YahooProvider(halal=halal, peers=peers)

    try:
        r = analyze(ticker, provider, s)
    except Exception as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r.to_dict(), ensure_ascii=False, indent=2, default=str))
    else:
        print(render(r, color=not a.no_color and sys.stdout.isatty()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
