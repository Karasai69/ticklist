"""Тесты API-слоя (без Django и без интернета)."""
import json

import pytest

from ticklist import api


@pytest.fixture(autouse=True)
def fresh_cache():
    api.clear_cache()
    yield
    api.clear_cache()


def test_demo_payload_shape():
    status, d = api.handle("aapl", {"demo": "1"})
    assert status == 200, d
    assert d["ticker"] == "AAPL" and d["demo"] is True
    assert d["verdict"]["code"] == "SKIP_WEAK"
    assert set(d["sections"]) == {"market", "fundamental", "technical"}
    assert len(d["sections"]["fundamental"]) == 10 and len(d["sections"]["technical"]) == 7
    assert all(c["status"] in ("pass", "partial", "fail", "na") for c in d["sections"]["technical"])
    ch = d["chart"]
    assert len(ch["candles"]) == len(ch["sma50"]) == len(ch["sma200"]) == api.CHART_DAYS
    assert set(ch["candles"][0]) == {"t", "o", "h", "l", "c", "v"}
    assert d["levels"]["base_start"] < d["levels"]["base_end"]
    assert d["fear_greed"] == 68
    assert 3 <= len(d["summary"]) <= 5 and "Current Ratio" in " ".join(d["summary"])
    json.dumps(d, ensure_ascii=False)          # всё сериализуется


@pytest.mark.parametrize("ticker,params,msg", [
    ("AAPL; DROP", {}, "Неверный тикер"),
    ("AAPL", {"goal": "forever"}, "goal"),
    ("AAPL", {"capital": "abc"}, "числом"),
    ("AAPL", {"capital": "5"}, "от"),
    ("AAPL", {"halal": "maybe"}, "halal"),
    ("AAPL", {"peers": "MSFT,<script>"}, "peers"),
])
def test_bad_params_are_400(ticker, params, msg):
    status, d = api.handle(ticker, params)
    assert status == 400 and msg in d["error"]


def test_params_parsing_and_defaults(tmp_path):
    halal = tmp_path / "halal.json"
    halal.write_text(json.dumps({"msft": "compliant"}), encoding="utf-8")
    p = api.parse_params("msft", {"capital": "5 000 000", "goal": "long"}, halal_file=halal)
    assert p["capital"] == 5_000_000 and p["goal"] == "long"
    assert p["halal"] == "compliant"                       # из файла, регистр не важен
    assert p["peers"] == tuple(api.DEFAULT_PEERS["MSFT"])   # конкуренты по умолчанию
    p2 = api.parse_params("MSFT", {"halal": "non_compliant", "peers": "aapl, orcl"}, halal_file=halal)
    assert p2["halal"] == "non_compliant" and p2["peers"] == ("AAPL", "ORCL")


def test_cache_avoids_second_download():
    from ticklist.data.demo import DemoProvider
    calls = {"n": 0}

    def factory(p):
        calls["n"] += 1
        return DemoProvider()

    p = api.parse_params("AAPL", {"demo": "1"})
    api.build_payload(p, factory)
    api.build_payload(p, factory)
    assert calls["n"] == 1


def test_provider_errors_become_502_and_missing_history_404():
    from ticklist.data.demo import DemoProvider

    class Broken(DemoProvider):
        def fundamentals(self, t):
            raise ConnectionError("network down")

    class Empty(DemoProvider):
        def history(self, t):
            return DemoProvider().history(t).head(10)

    s, d = api.handle("XYZ", {}, provider_factory=lambda p: Broken())
    assert s == 502 and "ConnectionError" in d["error"]
    api.clear_cache()
    s, d = api.handle("XYZ", {}, provider_factory=lambda p: Empty())
    assert s == 404
