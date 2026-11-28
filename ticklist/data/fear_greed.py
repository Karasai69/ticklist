"""Индекс страха и жадности CNN (неофициальный JSON-эндпоинт; может измениться без предупреждения).

CNN отвечает ошибкой 418 на запросы без браузерных заголовков, поэтому притворяемся браузером.
"""
from __future__ import annotations

URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://edition.cnn.com/markets/fear-and-greed",
    "Origin": "https://edition.cnn.com",
}


def fetch_fear_greed(timeout: float = 10) -> float | None:
    try:
        import requests
        r = requests.get(URL, timeout=timeout, headers=HEADERS)
        r.raise_for_status()
        return float(r.json()["fear_and_greed"]["score"])
    except Exception:
        return None
