"""Настройки Django для Ticklist. База данных не нужна: всё считается на лету и кэшируется в памяти."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
PROJECT_DIR = BASE_DIR.parent                              # корень репозитория (там пакет ticklist)
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):          # хостинг Render сам сообщает адрес сайта
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])

INSTALLED_APPS = ["api"]
MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]
ROOT_URLCONF = "server.urls"
WSGI_APPLICATION = "server.wsgi.application"
DATABASES = {}
USE_TZ = True
TIME_ZONE = "Asia/Almaty"
LANGUAGE_CODE = "ru"

# Собранный фронтенд (npm run build) — Django может отдавать его сам, без Vite
FRONTEND_DIST = PROJECT_DIR / "frontend" / "dist"

# Файлы, которые можно править руками
TICKLIST_HALAL_FILE = BASE_DIR / "data" / "halal.json"   # {"AAPL": "compliant", ...}
TICKLIST_PEERS_FILE = BASE_DIR / "data" / "peers.json"   # {"AAPL": ["MSFT", "GOOGL"], ...}
