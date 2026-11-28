"""Тесты на синтетических сценариях — без интернета."""
import pandas as pd
import pytest

from ticklist import Settings, analyze
from ticklist.data.base import DataProvider
from ticklist.data.demo import DemoProvider
from ticklist.data.synthetic import make_ohlcv
from ticklist.indicators import find_base, rsi, sma
from ticklist.models import Fundamentals, InsiderTrade, MarketData, Status
from ticklist.rules import fundamental

S = Settings()


def strong_fundamentals(ticker="TEST", **kw) -> Fundamentals:
    base = dict(ticker=ticker, name="Test Co", sector="Technology", pe=28.0,
                eps_annual=[2.0, 2.3, 2.7, 3.1, 3.6], roe=0.30, current_ratio=2.0, debt_to_equity=0.1,
                net_margin=0.30, peer_net_margins=[0.10, 0.15, 0.20, 0.25], fcf_annual=[1e9, 1.2e9, 1.5e9],
                insider_trades=[InsiderTrade("Director", True)], recommendation_mean=1.8, target_price=999.0)
    base.update(kw)
    return Fundamentals(**base)


class FakeProvider(DataProvider):
    def __init__(self, f, hist, halal="compliant", market_up=True):
        self.f, self.hist, self.h, self.up = f, hist, halal, market_up

    def fundamentals(self, t): return self.f
    def history(self, t): return self.hist
    def halal_status(self, t): return self.h

    def market(self, tickers):
        up = make_ohlcv([(0, 400), (399, 520)], seed=2)
        down = make_ohlcv([(0, 520), (399, 380)], seed=2)
        vix_down = make_ohlcv([(0, 40), (399, 25)], seed=4)
        vix_up = make_ohlcv([(0, 25), (399, 45)], seed=4)
        idx, vix = (up, vix_down) if self.up else (down, vix_up)
        return MarketData({t: (vix if t.startswith("VIX") else idx) for t in tickers}, 50)


# --- Свечи-сценарии -------------------------------------------------------------
UPTREND_BASE = [(0, 100), (200, 140), (290, 170), (300, 180), (330, 165), (360, 178), (399, 175)]
PULLBACK = [(0, 100), (200, 140), (290, 170), (300, 180), (330, 166), (360, 179), (392, 172), (399, 166.5)]
DOWNTREND = [(0, 200), (150, 180), (300, 140), (399, 110)]


def breakout_history():
    # база 165–180, затем 2 дня назад пробой с объёмом ×2.5
    pts = [(0, 100), (200, 140), (290, 170), (300, 179), (330, 166), (360, 178), (396, 172), (397, 182), (399, 183)]
    return make_ohlcv(pts, seed=11, noise=0.003, wick=0.002, spikes={397: 2.5})


# --- Индикаторы ------------------------------------------------------------------
def test_sma_and_rsi_basic():
    s = pd.Series(range(1, 31), dtype=float)
    assert sma(s, 5).iloc[-1] == pytest.approx(28.0)
    assert rsi(s, 14).iloc[-1] == pytest.approx(100.0)   # одни росты


def test_find_base_detects_range():
    df = make_ohlcv(UPTREND_BASE, seed=1, noise=0.003, wick=0.002)
    b = find_base(df, 0, S.base_min_days, S.base_max_width, S.base_prior_rise)
    assert b is not None and b.days >= 25 and b.width <= 0.20


# --- Фундаментал ---------------------------------------------------------------
def test_debt_equity_is_strict():
    assert fundamental.check_debt_equity(strong_fundamentals(debt_to_equity=0.29), S).status == Status.PASS
    assert fundamental.check_debt_equity(strong_fundamentals(debt_to_equity=0.30), S).status == Status.FAIL


def test_bank_skips_balance_checks():
    f = strong_fundamentals(sector="Financial Services", current_ratio=None, debt_to_equity=5)
    assert fundamental.check_current_ratio(f, S).status == Status.NA
    assert fundamental.check_debt_equity(f, S).status == Status.NA


def test_pe_vs_sector():
    assert fundamental.check_pe(strong_fundamentals(pe=30)).status == Status.PASS      # ≤ 32.5
    assert fundamental.check_pe(strong_fundamentals(pe=36)).status == Status.PARTIAL
    assert fundamental.check_pe(strong_fundamentals(pe=45)).status == Status.FAIL
    assert fundamental.check_pe(strong_fundamentals(pe=-5)).status == Status.FAIL
    assert fundamental.check_pe(strong_fundamentals(pe=None)).status == Status.NA          # нет данных — не провал
    assert fundamental.check_pe(strong_fundamentals(pe=30, sector="")).status == Status.NA


def test_big_ceo_sale_fails_insiders():
    f = strong_fundamentals(insider_trades=[InsiderTrade("CEO", False, 0.35)])
    assert fundamental.check_insiders(f, S).status == Status.FAIL


# --- Вердикты ------------------------------------------------------------------
def test_demo_matches_mockup():
    r = analyze("AAPL", DemoProvider())
    assert r.scores["fundamental"] == pytest.approx(5.5 / 9, abs=1e-3)
    assert r.verdict.code == "SKIP_WEAK"
    assert r.levels["phase"] == 2
    assert r.plan is None


def test_not_halal_stops():
    r = analyze("X", FakeProvider(strong_fundamentals(), make_ohlcv(UPTREND_BASE), halal="non_compliant"))
    assert r.verdict.code == "NOT_HALAL" and r.plan is None


def test_downtrend_waits_for_trend():
    r = analyze("X", FakeProvider(strong_fundamentals(), make_ohlcv(DOWNTREND, seed=3)))
    assert r.levels["phase"] == 4
    assert r.verdict.code == "WAIT_TREND"
    assert r.plan is None          # при неправильном тренде план не показываем


def test_pullback_buy_signal():
    r = analyze("X", FakeProvider(strong_fundamentals(), make_ohlcv(PULLBACK, seed=5, noise=0.003, wick=0.002)))
    pb = next(c for c in r.checks if c.id == "entry_pullback")
    assert pb.status == Status.PASS, pb
    assert r.levels["base_bottom"] > 160          # база не уезжает вниз в зону роста
    assert r.verdict.code == "BUY" and r.plan.mode == "pullback"
    assert r.plan.stop < r.plan.entry < r.plan.target


def test_sideways_in_middle_of_base_waits():
    r = analyze("X", FakeProvider(strong_fundamentals(), make_ohlcv(UPTREND_BASE, seed=1)))
    assert r.verdict.code == "WAIT_ENTRY" and r.plan.mode == "watch"


def test_breakout_buy_and_market_soft_block():
    hist = breakout_history()
    loose = Settings(min_reward_risk=1.0)      # в этом сценарии прибыль/риск 1.4 : 1
    r = analyze("X", FakeProvider(strong_fundamentals(), hist), loose)
    bo = next(c for c in r.checks if c.id == "entry_breakout")
    assert bo.status == Status.PASS, bo
    assert r.verdict.code == "BUY" and r.plan.mode == "breakout"

    r2 = analyze("X", FakeProvider(strong_fundamentals(), hist, market_up=False), loose)
    assert r2.verdict.code == "WAIT_MARKET"


def test_low_reward_risk_blocks_buy():
    r = analyze("X", FakeProvider(strong_fundamentals(), breakout_history()))
    assert r.plan.reward_risk < 2
    assert r.verdict.code == "WAIT_RR" and r.plan is not None


def test_unknown_halal_blocks_buy_but_shows_analysis():
    hist = make_ohlcv(PULLBACK, seed=5, noise=0.003, wick=0.002)
    r = analyze("X", FakeProvider(strong_fundamentals(), hist, halal=None))
    assert r.verdict.code == "CHECK_HALAL" and r.plan is not None
    assert analyze("X", FakeProvider(strong_fundamentals(), hist)).verdict.code == "BUY"


def test_plan_respects_position_and_loss_limits():
    s = Settings(capital_kzt=10_000_000, max_position_pct=0.10, usd_kzt=500)
    r = analyze("X", FakeProvider(strong_fundamentals(), breakout_history()), s)
    p = r.plan
    assert p.position_kzt == 1_000_000
    assert p.stop >= p.entry * (1 - s.max_loss_pct) - 0.01
    assert p.shares == int(1_000_000 / 500 / p.entry)


def test_json_export():
    d = analyze("AAPL", DemoProvider()).to_dict()
    assert d["verdict"]["code"] == "SKIP_WEAK"
    assert all(isinstance(c["status"], str) for c in d["checks"])


# --- Инсайдеры: разбор сделок Yahoo ---------------------------------------------
def test_vest_then_sell_is_not_a_big_sale():
    """Данные AAPL из Yahoo: CEO получил 99 878 акций по вестингу и продал 25 412 — это не «крупная продажа»."""
    from datetime import datetime, timezone
    from ticklist.data.yahoo import parse_insiders
    tx = pd.DataFrame([
        {"Insider": "TERNUS JOHN", "Position": "Chief Executive Officer", "Shares": 25412,
         "Text": "Sale at price 331.38 - 334.05 per share.", "Value": 8460740.0, "Start Date": "2026-10-02"},
        # реальный формат Yahoo для вестинга: пустой Text, Value = NaN
        {"Insider": "TERNUS JOHN", "Position": "Chief Executive Officer", "Shares": 99878,
         "Text": "", "Value": float("nan"), "Start Date": "2026-10-01"},
        {"Insider": "LEVINSON ARTHUR D", "Position": "Director", "Shares": 50000,
         "Text": "Stock Gift at price 0.00 per share.", "Value": 0.0, "Start Date": "2026-11-16"},
        {"Insider": "DOE JANE", "Position": "Chief Financial Officer", "Shares": 40000,
         "Text": "Sale at price 300.00 per share.", "Value": 12e6, "Start Date": "2026-09-15"},
    ])
    roster = pd.DataFrame([{"Name": "TERNUS JOHN", "Shares Owned Directly": 59567, "Shares Owned Indirectly": None},
                           {"Name": "DOE JANE", "Shares Owned Directly": 60000, "Shares Owned Indirectly": 0}])
    trades = parse_insiders(tx, roster, datetime(2026, 6, 1, tzinfo=timezone.utc))
    by = {t.name: t for t in trades}
    assert by["TERNUS JOHN"].pct_of_holding == 0          # продал меньше, чем получил
    assert "LEVINSON ARTHUR D" not in by                   # подарок — не продажа
    assert by["DOE JANE"].pct_of_holding == pytest.approx(0.40)   # 40 000 / (60 000 + 40 000)
    c = fundamental.check_insiders(strong_fundamentals(insider_trades=trades), S)
    assert c.status == Status.FAIL and "Cfo Doe Jane".lower() in c.detail.lower()


def test_eps_years_plural():
    c = fundamental.check_eps(strong_fundamentals(eps_annual=[1, 1.2, 1.4, 1.7]), S)
    assert "4 года" in c.detail


# --- Запасные расчёты, когда Yahoo не отдаёт сводку (облачный сервер) -------------
def test_ratios_from_statements():
    from ticklist.data.yahoo import ratios_from_statements
    cols = pd.to_datetime(["2026-06-30", "2025-06-30"])        # Yahoo: новые годы слева
    income = pd.DataFrame({cols[0]: [100.0, 400.0], cols[1]: [80.0, 350.0]}, index=["Net Income", "Total Revenue"])
    balance = pd.DataFrame({cols[0]: [500.0, 300.0, 200.0, 100.0], cols[1]: [450.0, 250.0, 210.0, 120.0]},
                           index=["Stockholders Equity", "Current Assets", "Current Liabilities", "Total Debt"])
    r = ratios_from_statements(income, balance)
    assert r["roe"] == pytest.approx(0.2) and r["net_margin"] == pytest.approx(0.25)
    assert r["current_ratio"] == pytest.approx(1.5) and r["debt_to_equity"] == pytest.approx(0.2)
    assert ratios_from_statements(None, None) == {"roe": None, "current_ratio": None, "debt_to_equity": None, "net_margin": None}


def test_pe_fallback_from_price_and_eps():
    r = analyze("X", FakeProvider(strong_fundamentals(pe=None), make_ohlcv(UPTREND_BASE)))
    pe = next(c for c in r.checks if c.id == "pe")
    assert pe.status != Status.NA and float(pe.value) == pytest.approx(175 / 3.6, abs=0.1)


def test_missing_data_gives_no_verdict():
    f = strong_fundamentals(roe=None, current_ratio=None, debt_to_equity=None, net_margin=None)
    r = analyze("X", FakeProvider(f, make_ohlcv(UPTREND_BASE)))
    assert r.verdict.code == "NO_DATA" and r.plan is None


def test_no_pe_fallback_when_currencies_differ():
    f = strong_fundamentals(pe=None, eps_comparable=False)
    r = analyze("X", FakeProvider(f, make_ohlcv(UPTREND_BASE)))
    assert next(c for c in r.checks if c.id == "pe").status == Status.NA
