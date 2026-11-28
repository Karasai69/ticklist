# 1) собираем интерфейс
FROM node:22-alpine AS ui
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2) Django + ядро; собранный интерфейс отдаёт сам Django
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DJANGO_DEBUG=0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn
COPY ticklist ./ticklist
COPY backend ./backend
COPY --from=ui /app/frontend/dist ./frontend/dist
WORKDIR /app/backend
# один процесс с потоками: кэш анализа живёт в памяти процесса
CMD ["sh", "-c", "gunicorn server.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120"]
