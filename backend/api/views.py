"""HTTP-обёртка. Вся логика — в ticklist/api.py (её проверяют тесты без Django)."""
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from ticklist import api


def _json(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"ensure_ascii": False})


@require_GET
def health(request):
    return _json({"ok": True})


@require_GET
def analyze_view(request, ticker):
    """GET /api/analyze/AAPL?goal=swing&capital=12000000&peers=MSFT,GOOGL&halal=compliant&demo=1"""
    status, data = api.handle(ticker, request.GET,
                              halal_file=settings.TICKLIST_HALAL_FILE,
                              peers_file=settings.TICKLIST_PEERS_FILE)
    return _json(data, status)
