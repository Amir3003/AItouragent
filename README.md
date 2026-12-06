---
title: Lanvek AI
emoji: ✈️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Lanvek AI

**Lanvek AI** — ИИ-ассистент подбора туров. Клиент описывает поездку обычным текстом («Дубай из Астаны с 20 января на 7 ночей, двое взрослых, бюджет 3 млн ₸»), а ассистент извлекает параметры, считает пакет «перелёт + отель + питание» и показывает только варианты в рамках бюджета. Заявка попадает менеджеру в Telegram и в CRM-панель `/admin`.

- Интерфейс и ответы на русском, английском и казахском.
- Цены индикативные: итоговый тариф подтверждает менеджер.
- Работает без внешних ключей (локальный движок); LLM подключается по желанию.

## Стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic v2, uvicorn (один воркер) |
| Данные | SQLite (WAL) локально, PostgreSQL (Neon и т. п.) в production |
| Frontend | HTML + vanilla JS + CSS без сборки, векторные SVG-иконки |
| Интеграции | Telegram Bot API, курсы Нацбанка РК, опционально OpenRouter / Gemini / Travelpayouts |
| Деплой | Docker, Docker Compose, Render, Railway, Hugging Face Spaces |

## Как это работает

Трёхагентный конвейер: линейный, с общим дедлайном 8 с, LLM вызывается не больше двух раз за запрос.

1. **Извлечение слотов** (`agents/extractor.py`): LLM в JSON-режиме или детерминированный парсер RU/EN/KK. Результат проверяется схемой Pydantic v2.
2. **Подбор** (`agents/optimizer.py`, `pricing_engine.py`): отели, перелёты, гибкие даты ±3 дня, цена по единой формуле `hotel + meal + flight`.
3. **Критик** (`agents/critic.py`): схема ответа запрещает варианты дороже бюджета, даты в прошлом и некорректный состав гостей.

Заявка (`POST /api/leads`) всегда пересчитывается на сервере по `hotel_id`, сохраняется в БД и уходит в Telegram. Менеджер работает с заявками, курсами валют, каталогом отелей, данными туристов и договором DOCX в `/admin`.

## Структура проекта

```
main.py               FastAPI-приложение, маршруты, middleware (лимиты, CSP/HSTS, CORS)
config.py             настройки из переменных окружения
schemas.py            Pydantic-модели запросов, слотов и ответов
agents/               конвейер: extractor → optimizer → critic, консультант, тексты RU/EN/KK
providers/            источники перелётов, отелей и курсов валют
pricing_engine.py     расчёт итоговой цены
db.py                 SQLite / PostgreSQL, миграции схемы
admin.py, crm_docs.py CRM-панель менеджера, договор DOCX
notifications.py      уведомления в Telegram
static/               интерфейс (index.html, admin.html, app.js, styles.css, brand/)
tools/                генерация брендовых ассетов (build_lanvek_brand.js)
tests/                pytest-набор
```

## Локальный запуск

```bash
git clone https://github.com/Amir3003/AItouragent.git lanvek-ai && cd lanvek-ai
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
ENVIRONMENT=development uvicorn main:app --reload --port 8000
```

Откройте <http://localhost:8000>. Без ключей работает локальный движок, дополнительно ничего настраивать не нужно. Тесты (временная БД, рабочая не затрагивается):

```bash
pytest -v
```

### Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
curl http://localhost:8000/health
```

База хранится в `./data` и переживает пересборку контейнера. Для публичного сервера поставьте перед контейнером HTTPS-прокси (Caddy, nginx), задайте `ENVIRONMENT=production` и `FORWARDED_ALLOW_IPS` равным IP прокси. Образ запускает один воркер: rate limiter и блокировки сессий живут в памяти процесса.

## Деплой

Образ собирается из `Dockerfile` (`python:3.11-slim`, пользователь UID 1000, `HEALTHCHECK` на `/health`, порт `${PORT:-7860}`).

**Render.** Кнопка: <https://render.com/deploy?repo=https://github.com/Amir3003/AItouragent>. Blueprint читает `render.yaml` (тариф `starter`, постоянный диск в `/app/data`, health check `/health`, генерация `SESSION_SECRET_KEY`). Секреты с `sync: false` (ключи LLM, Telegram) необязательны. Для бесплатного тарифа без диска используйте `render.free.yaml`: файловая система эфемерна, поэтому для сохранения заявок, курсов и правок каталога задайте `DATABASE_URL=postgresql://…` (Neon и т. п.).

**Railway.** New Project → Deploy from GitHub repo, добавьте Volume в `/app/data`, переменные `ENVIRONMENT=production`, `FORWARDED_ALLOW_IPS=*`, Healthcheck Path `/health`.

## Переменные окружения

Полный список с комментариями — в `.env.example` (там только безопасные плейсхолдеры). Реальные ключи и пароли в репозиторий не коммитятся.

| Переменная | Назначение |
|---|---|
| `ENVIRONMENT` | `development` или `production` (в production: Secure-cookie, HSTS, закрыты `/docs` и `/openapi.json`) |
| `SESSION_SECRET_KEY` | HMAC-ключ cookie, ≥ 32 символов; если не задан, контейнер генерирует его в `/app/data` |
| `DATABASE_URL` | SQLite-файл или `postgresql://…`; схема создаётся и мигрируется при старте |
| `ADMIN_PASSWORD` | пароль менеджера для `/admin` (в production без него панель отключена) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | необязательно: уведомления о заявках |
| `OPENROUTER_API_KEY`, `GEMINI_API_KEY` | необязательно: LLM-извлечение слотов |
| `FORWARDED_ALLOW_IPS` | чьим заголовкам `X-Forwarded-For` доверять (за облачным прокси — `*`) |
| `ALLOWED_ORIGINS` | origin'ы для CORS |

## Лицензии на материалы

Фоны стран в `static/countries/*.jpg` — фотографии с [Unsplash](https://unsplash.com) (Unsplash License), уменьшены и сжаты для веба; одноимённые `*.svg` — векторные запасные варианты. Знак Lanvek AI — оригинальная работа (`static/favicon.svg`, исходник генерации в `tools/build_lanvek_brand.js`).

Девять фонов стран заменены (четыре из них — `spain`, `italy`, `czechia`, `georgia` — повторно, на более яркие и узнаваемые дневные кадры) на яркие солнечные кадры с [Wikimedia Commons](https://commons.wikimedia.org) (кадрированы до 16:9, 1600×900, ~270 КБ; оригиналы не изменялись по смыслу, только обрезка и сжатие). Источники и лицензии:

| Файл | Кадр | Автор | Лицензия |
|---|---|---|---|
| `germany.jpg` | Замок Нойшванштайн, Бавария | cameralends | CC0 |
| `spain.jpg` | Старый город Тосса-де-Мар, Коста-Брава | Txllxt TxllxT | CC BY-SA 4.0 |
| `france.jpg` | Эйфелева башня с площади Трокадеро, Париж | NonOmnisMoriar | CC BY-SA 3.0 |
| `italy.jpg` | Колизей, Рим | Dietmar Rabich | CC BY-SA 4.0 |
| `greece.jpg` | Три купола Ии, Санторини | Giles Laurent | CC BY-SA 4.0 |
| `cyprus.jpg` | Бухта Фиг-Три, Протарас (с воздуха) | dronepicr | CC BY 2.0 |
| `czechia.jpg` | Пражский Град и Старый город днём | Diego Delso | CC BY-SA 4.0 |
| `georgia.jpg` | Панорама Тбилиси: Мост Мира, Нарикала, Самеба (с лёгкой цветокоррекцией) | GeoO | CC BY-SA 4.0 |
| `europe.jpg` | Доломитовые Альпы, Селва / Сасслонч | Wolfgang Moroder | CC BY-SA 3.0 |

Фото `argentina`, `austria`, `egypt`, `hungary`, `indonesia`, `maldives`, `montenegro`, `sri-lanka`, `thailand`, `turkey`, `uae`, `vietnam` оставлены без изменений.
