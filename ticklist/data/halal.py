"""Источники статуса халяльности.

- ManualHalal — свой список (JSON-файл или словарь). Бесплатно, работает сразу.
- ZoyaHalal — Zoya API (платный, есть бесплатный sandbox для разработчиков).
  Формат запроса ниже нужно сверить с актуальной документацией Zoya перед использованием.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol


class HalalSource(Protocol):
    def status(self, ticker: str) -> str | None: ...


class ManualHalal:
    """{"AAPL": "compliant", "JPM": "non_compliant"}"""

    def __init__(self, data: dict[str, str] | str | Path | None = None):
        if isinstance(data, (str, Path)):
            data = json.loads(Path(data).read_text(encoding="utf-8"))
        self.data = {k.upper(): v for k, v in (data or {}).items()}

    def status(self, ticker: str) -> str | None:
        return self.data.get(ticker.upper())


class ZoyaHalal:
    URL = "https://api.zoya.finance/graphql"   # сверить с документацией
    QUERY = """query($symbol: String!) { basicCompliance { report(symbol: $symbol) { symbol status } } }"""

    def __init__(self, api_key: str, timeout: float = 10):
        self.api_key, self.timeout = api_key, timeout

    def status(self, ticker: str) -> str | None:
        import requests
        try:
            r = requests.post(self.URL, json={"query": self.QUERY, "variables": {"symbol": ticker.upper()}},
                              headers={"Authorization": self.api_key}, timeout=self.timeout)
            r.raise_for_status()
            st = r.json()["data"]["basicCompliance"]["report"]["status"]
        except Exception:
            return None
        st = str(st).upper()
        return "compliant" if st == "COMPLIANT" else "non_compliant" if st in ("NON_COMPLIANT", "NOT_COMPLIANT") else None
