# Ticklist — чек-лист для акций по тикеру

Ядро анализатора: по тикеру проходит чек-лист из видео «Қандай акцияға ақша саламыз?» плюс собственные правила
(фильтр рынка SPY/QQQ/VIXY, фазы, база/пробой) и выдаёт вердикт и план сделки.

## Быстрый старт

```bash
pip install -r requirements.txt

# без интернета — демо-данные Apple из видео
python -m ticklist AAPL --demo

# реальные данные (yfinance)
python -m ticklist AAPL --halal compliant --peers MSFT,GOOGL,META,AMZN,NVDA --usd-kzt 510
python -m ticklist AAPL --goal long --json > aapl.json

# тесты
pytest -q
```

Халяльность: `--halal compliant|non_compliant` вручную, `--halal-file halal.json` со списком
(`{"AAPL": "compliant"}`) или `--zoya-key KEY` для Zoya API (формат запроса сверить с их документацией).

## Структура

```
ticklist/
  config.py          все пороги стратегии (Settings) и таблица P/E по секторам
  models.py          Check, Fundamentals, TradePlan, Verdict, AnalysisResult
  indicators.py      SMA, RSI, поиск базы, объём рост/падение
  rules/market.py    1. фильтр рынка (SPY, QQQ, VIXY) + страх/жадность
  rules/fundamental.py  I. 10 проверок бизнеса
  rules/technical.py    II. фаза, SMA, база, вход А (пробой), вход Б (откат), RSI, объём
  strategy.py        III. план сделки, баллы, вердикт
  analyzer.py        analyze(ticker, provider, settings) — точка входа
  data/yahoo.py      реальные данные через yfinance
  data/halal.py      ручной список / Zoya API
  data/fear_greed.py индекс CNN (неофициальный эндпоинт)
  data/demo.py       демо-данные без интернета
tests/               сценарии: откат, пробой, боковик, падение, не халяль, мягкая блокировка рынка
```

## Как считаются ключевые вещи

- **Статусы:** ✓ = 1 балл, ! = 0.5, ✕ = 0, «–» не учитывается. Балл раздела = сумма / число применимых.
  Халяльность в балл не входит — это стоп-фактор.
- **Фаза:** 2 (рост) — цена выше SMA 200 и SMA 200 за 20 дней выросла > 0.5%; 4 (падение) — наоборот;
  иначе 3 (стоит на месте), если до этого SMA 200 росла, или 1 (накопление), если падала.
- **База:** самый длинный боковик ≥ 25 дней с коридором ≤ 20%, начинается с момента, когда цена впервые
  дошла до верха коридора; перед ней — рост ≥ 10% за 60 дней.
- **Вход А (пробой):** закрытие выше верха базы за последние 5 дней, объём в день пробоя ≥ 1.5 × средний за 50 дней,
  цена ушла не дальше 5% от верха. Стоп — середина базы.
- **Вход Б (откат):** цена ≤ 5% над поддержкой (низ базы), объём на откате падает или RSI ≤ 40. Стоп — на 2.5% ниже поддержки.
- **Стоп** никогда не глубже `max_loss_pct` (7%). **Позиция** = 15% капитала.
- **Вердикт** (первое совпадение): не халяль → «Не подходит»; бизнес < 70% → «Пропустить»;
  фаза 3/4 или цена ниже SMA 200 → «Ждать: тренд»; есть вход А или Б → «Покупать» (или «Ждать: рынок падает»
  при плохом фильтре рынка); иначе «Ждать точку входа».
  Перед «Покупать» ещё два строгих условия: статус халяльности должен быть подтверждён (иначе «Сначала проверь халяльность»)
  и прибыль/риск не ниже 2 : 1 (иначе «Ждать: невыгодная сделка»).

## Сайт (Django + React)

Самый простой способ — дважды кликнуть **`run_site.bat`** (Windows). Он сам установит пакеты при первом запуске,
поднимет API и интерфейс и откроет браузер на http://localhost:5173. Нужен Node.js (https://nodejs.org).

Вручную, в двух терминалах:

```bash
# 1) API
pip install -r requirements.txt
cd backend
python manage.py runserver        # http://127.0.0.1:8000/api/analyze/AAPL

# 2) интерфейс
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

Один сервер без Vite: `cd frontend && npm run build`, после этого Django сам отдаёт собранный интерфейс на http://127.0.0.1:8000.

Вкладка «Наблюдение» — таблица твоих акций с вердиктами (список хранится в браузере). Под вердиктом — короткий вывод текстом (`ticklist/summary.py`).

### API

`GET /api/analyze/<тикер>?goal=swing|long&capital=12000000&peers=MSFT,GOOGL&halal=compliant&usd_kzt=510&demo=1`

Ответ — JSON: `verdict`, `scores`, `sections` (market / fundamental / technical), `plan`, `levels`, `chart`
(200 свечей + SMA 50/200), `fear_greed`. Ошибки — `{"error": "..."}` с кодом 400 / 404 / 502. Ответ кэшируется на 15 минут.

Файлы, которые можно править руками:
- `backend/data/halal.json` — статусы халяльности (проверяй на Zoya);
- `backend/data/peers.json` — конкуренты для сравнения маржи.

Вся логика API — в `ticklist/api.py` (без Django, покрыта тестами `tests/test_api.py`); `backend/api/views.py` — тонкая обёртка.

### Структура сайта

```
backend/            Django: server/ (настройки, urls), api/ (views), data/ (halal.json, peers.json)
frontend/           Vite + React: src/components/ — PriceChart, Checklist, Verdict, ScoreRings, TradeCalc, FearGreed
run_site.bat        запуск всего одним кликом
run_checks.bat      тесты + отчёты по AAPL / MSFT / NVDA в папку reports/
```

### Публикация

`Dockerfile` собирает интерфейс и запускает Django через gunicorn; `render.yaml` — готовая настройка для Render.com
(бесплатный тариф). Локально: `docker build -t ticklist . && docker run -p 8000:8000 ticklist`.
Yahoo может ограничивать запросы с облачных серверов — тогда на опубликованном сайте остаётся режим «демо».

## Ограничения

- yfinance — неофициальная библиотека, Yahoo может ограничивать частые запросы: в веб-версии нужен кэш.
- Конкурентов для сравнения маржи нужно передавать (`--peers`), иначе проверка «–».
- Оценка новостей (AI) — следующий шаг, сейчас поле `news_sentiment` пустое.

Не инвестиционная рекомендация.
