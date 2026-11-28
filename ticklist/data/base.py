"""Интерфейс источника данных. Любой провайдер (Yahoo, демо, тестовый) реализует эти 4 метода."""
from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from ..models import Fundamentals, MarketData


class DataProvider(ABC):
    @abstractmethod
    def fundamentals(self, ticker: str) -> Fundamentals: ...

    @abstractmethod
    def history(self, ticker: str) -> pd.DataFrame:
        """Дневные свечи минимум за ~1.5 года: колонки Open High Low Close Volume, индекс — даты."""

    @abstractmethod
    def halal_status(self, ticker: str) -> str | None:
        """"compliant" | "non_compliant" | None (неизвестно)."""

    @abstractmethod
    def market(self, tickers: tuple[str, ...]) -> MarketData | None: ...
