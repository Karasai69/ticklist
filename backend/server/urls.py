from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve


def index(request):
    """Если фронтенд собран (frontend/dist), отдаём его; иначе подсказка."""
    page = settings.FRONTEND_DIST / "index.html"
    if page.exists():
        return FileResponse(open(page, "rb"), content_type="text/html; charset=utf-8")
    return JsonResponse({"ok": True, "hint": "API работает. Интерфейс: cd frontend && npm run dev -> http://localhost:5173"},
                        json_dumps_params={"ensure_ascii": False})


urlpatterns = [
    path("api/", include("api.urls")),
    re_path(r"^assets/(?P<path>.*)$", serve, {"document_root": settings.FRONTEND_DIST / "assets"}),
    path("", index),
]
