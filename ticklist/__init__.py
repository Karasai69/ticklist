"""Ticklist — автоматический анализ акций по чек-листу."""
from .analyzer import analyze
from .config import Settings

__all__ = ["analyze", "Settings"]
