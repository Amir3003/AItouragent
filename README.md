---
title: Altolite AI
emoji: ✈️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Altolite AI

Ассистент подбора туров: пользователь описывает поездку обычным текстом («Дубай из Астаны с 20 января на 7 ночей, двое взрослых, бюджет 3 млн ₸»), а **Altolite AI** извлекает параметры, считает пакет «перелёт + отель + питание» и показывает только варианты, которые укладываются в бюджет. Цены **индикативные**: итоговый тариф подтверждает менеджер, поэтому заявка сначала уходит ему в Telegram.

Языки интерфейса и ответов: русский, английский, казахский.

## Архитектура

```
Браузер (static/: HTML + vanilla JS, без сборки)
   │  HttpOnly-cookie сессии, apiFetch с таймаутом и AbortController
   ▼
FastAPI (main.py) ── middleware: лимит тела 64 КБ, CSP/HSTS-заголовки, CORS по списку, rate limiter
   │
   ├─ POST /api/agent/chat ──► AltolitePipeline (agents/orchestrator.py, общий дедлайн 8 с)
   │      1. IntentAndSlotExtractorAgent   LLM (JSON-режим) или локальный парсер RU/EN/KK
   │      2. RouteAndBudgetOptimizerAgent  подбор отелей, перелёты, гибкие даты ±3 дня, топ-5
   │      3. PydanticCriticAndValidatorAgent  проверка выдачи схемой AltoliteItineraryResponse + ответ
   ├─ POST /api/v1/reprice   точный пересчёт цены на сервере (питание, номер, дата)
   ├─ POST /api/leads        заявка → SQLite → уведомление в Telegram
   ├─ GET  /api/agent/session, POST /api/agent/reset, GET /api/v1/meta, GET /api/flights/search, GET /health
   ▼
SQLite (WAL, версия схемы в PRAGMA user_version): hotels, sessions, leads
```

**Трёхагентный конвейер.** Линейный и ограниченный по времени: цикла «агент ↔ агент» нет, LLM вызывается не больше двух раз за запрос.
- *Извлечение слотов.* С API-ключом: JSON-режим, строгая валидация `ExtractedTravelSlots.model_validate_json()`, один self-correction retry с текстом ошибки Pydantic, повторы на 429/5xx/таймаутах с экспоненциальной паузой и circuit breaker. При сбое — откат на детерминированный парсер с записью причины в лог. Без ключей парсер работает сам (линейное время, защищён от ReDoS).
- *Подбор.* Единая формула `total = hotel + meal + flight` (`pricing_engine.py`); бюджет проверяется по **итоговой** цене, иначе ответ `BUDGET_MISMATCH` с минимальной суммой.
- *Критик.* Схема `AltoliteItineraryResponse` запрещает варианты дороже бюджета, даты в прошлом и некорректный состав гостей; ответ формируется на языке запроса.

**Pydantic v2** используется на всех границах: запросы (`ChatRequest`, `LeadCreateRequest`, `RepriceRequest`), слоты, каталог, ответы. Цена и название отеля в заявке всегда пересчитываются на сервере по `hotel_id`.

**Сессии.** Идентификатор выдаёт сервер (`secrets.token_urlsafe(32)`), cookie `altolite_session` подписана HMAC, HttpOnly, SameSite=Lax; TTL 24 часа, просроченные сессии удаляет фоновая задача.

**Загранпаспорта.** Когда подборка показана, ассистент один раз за сессию спрашивает, у всех ли туристов есть действующие загранпаспорта, и называет точную дату: возвращение + минимальный срок (`PASSPORT_MIN_VALIDITY_DAYS` в `schemas.py`, по умолчанию 180 дней). Вопрос не блокирует подбор. Ответ («да, у всех есть», «ребёнку оформляем») распознаётся на русском, английском и казахском и сохраняется в `has_valid_passports` / `passport_notes`. В форме заявки есть переключатель статуса паспортов; сервер сам считает `lead_grade`: `hot` (паспорта подтверждены), `warm` (не уточнено), `cold` (документы нужно готовить).

**Telegram.** Каждая заявка сохраняется в `leads` (`status=new`) и отправляется менеджеру русскоязычным сообщением: карточка с оценкой лида, статусом паспортов и готовым текстом для клиента в WhatsApp (блок `<pre>`, копируется одним нажатием). Эмодзи используются только в этом сообщении, веб-интерфейс построен на векторных SVG-иконках. Без `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` заявка всё равно сохраняется со статусом уведомления `pending_notification`.

**Консультант (`agents/advisor.py`, `agents/knowledge.py`).** Между извлечением слотов и подбором работает слой экспертных рекомендаций: сезонность и погода по 12 месяцам для каждого направления, исключения («не Таиланд»), хабы и пересадки (Стамбул, Дубай, Доха), питание по регионам, виллы и несколько номеров для разделённой компании, гибкость города вылета и дат. Открытый запрос («в феврале, чтобы море и город») получает 2–3 страны с обоснованием, а не шаблон «уточните направление». Бюджет не блокирует выдачу: без него показываются варианты оптимальный / комфорт / премиум. Защита от зацикливания: после одного уточняющего ответа без новых данных бот принимает допущения (топ-направление, 7 ночей, 2 взрослых) и прямо говорит об этом. Факты о пересадках и питании — общие ориентиры, расписание проверяет менеджер. Направления Маврикий, Хайнань и Фукуок — только консультация, без автоматического расчёта. Синтетический датасет диалогов (вымышленные, без персональных данных): `tests/data/synthetic_kz_travel_dialogues.json`, прогоняется в `tests/test_consultant_dialogues.py`.

**Телефоны.** Один набор правил для казахстанских номеров на сервере (`validators.py`) и в браузере (`static/phone.js`): принимаются `8…`, `7…`, `+7…`, `7083…` без кода страны, маска `+7 (7XX) XXX-XX-XX`, хранение как `+77083252520`, ссылка `wa.me` только из цифр. Некорректный номер отклоняется до сохранения заявки.

**Кабинет агента в `/admin`.** В карточке заявки: выбор оператора, номер заявки у оператора, лицензия оператора (номера и даты лицензий вносятся во вкладке настроек вручную — в коде их нет), реквизиты агентства, данные туристов (ИИН с проверкой контрольной суммы, паспорт, даты), загрузка сканов по одноразовой ссылке клиента, выгрузка ZIP со сканами и скачивание договора DOCX (`crm_docs.py`, `python-docx`). Договор — шаблон, перед использованием его должен проверить юрист. Паспортные данные и файлы хранятся в БД, ограничены лимитом загрузок (`UPLOAD_RATE_LIMIT`) и доступны только после входа в `/admin`.

**Панель менеджера `/admin`.** Вход по паролю `ADMIN_PASSWORD` (подписанная HttpOnly-cookie на 30 дней). Вкладка «Заявки клиентов»: KPI, фильтры по статусу и приоритету, поиск, смена статуса (новая / в работе / забронировано / отказ), заметка менеджера, удаление и кнопка «Открыть в WhatsApp» с готовым текстом. Вкладка «Курсы валют и каталог отелей»: курсы USD и EUR к тенге (применяются сразу к новым расчётам) и цена за ночь, рейтинг и флаг первой линии для каждого из 50 отелей. **На бесплатном плане Render диска нет: SQLite пересоздаётся при каждом деплое. Чтобы заявки, курсы и правки каталога не пропадали, задайте `DATABASE_URL=postgresql://…` (Neon и т.п.) или используйте тариф с persistent disk** (см. `render.yaml`).

## Переменные окружения

Скопируйте `.env.example` в `.env`. Все значения в нём — безопасные плейсхолдеры.

| Переменная | Назначение |
|---|---|
| `ENVIRONMENT` | `development` или `production`. В production: `Secure`-cookie, HSTS, отключены `/docs`, `/redoc`, `/openapi.json` |
| `SESSION_SECRET_KEY` | HMAC-ключ cookie, ≥ 32 символов. Если не задан, контейнер сгенерирует ключ и сохранит в `/app/data/.session_secret` |
| `DATABASE_URL` | `sqlite:///./altolite_ai.db` локально; в Docker по умолчанию `sqlite:////app/data/altolite_ai.db`. Значение `postgresql://…` (например Neon) включает PostgreSQL: схема создаётся и мигрируется при старте, заявки, статусы, заметки, курсы и цены отелей переживают редеплой и засыпание |
| `OPENROUTER_API_KEY`, `GEMINI_API_KEY` | необязательно: LLM-извлечение слотов |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | необязательно: уведомления о заявках |
| `ADMIN_PASSWORD` | пароль менеджера для `/admin`. В production без него панель отключена (вход возвращает 503); в development используется локальный пароль по умолчанию |
| `HOTELS_LIVE_ENABLED`, `HOTELS_LIVE_BASE_URL` | живые цены отелей (по умолчанию выключено): адрес совместимого с Hotellook `cache.json` API + `TRAVELPAYOUTS_TOKEN`. Hotellook закрыт 20.10.2025, поэтому без рабочего источника поиск идёт по каталогу из 50 отелей |
| `KZT_PER_USD` | индикативный курс по умолчанию, пока курс Нацбанка ещё не загружен; менеджер может переопределить USD и EUR в `/admin` (хранится в БД) |
| `FX_SYNC_ENABLED`, `FX_NBK_URL`, `FX_FALLBACK_URL`, `FX_TIMEOUT_S`, `FX_TTL_S` | автокурс USD/EUR к ₸: фид Нацбанка РК (`rates_all.xml`), резерв `open.er-api.com`, таймаут источника ≤ 4 с, кэш 6 ч; последний успешный курс сохраняется в БД. В `/admin` режим «Авто» = курс НБ РК + надбавка туроператора (по умолчанию 9 ₸, 0–20 ₸), режим «Ручной курс» = фиксированные значения |
| `ALLOWED_ORIGINS` | origin'ы для CORS (интерфейс на том же домене в них не нуждается) |
| `PORT` | порт приложения; Render и Railway задают его сами, по умолчанию 7860 (порт Hugging Face Spaces); в `docker-compose.yml` закреплён 8000 |
| `FORWARDED_ALLOW_IPS` | чьим заголовкам `X-Forwarded-For` доверять. За прокси облака — `*`; на VPS с nginx/Caddy — IP прокси |

## Способ 1. Docker Compose (локально или VPS)

```bash
git clone https://github.com/Amir3003/AItouragent.git altolite-ai && cd altolite-ai
cp .env.example .env          # при желании добавьте ключи LLM и Telegram
docker compose up -d --build
curl http://localhost:8000/health
```

База `altolite_ai.db` лежит в `./data` и переживает пересборку контейнера. Резервная копия — копирование каталога `data/` (при работающем сервисе берите все файлы `altolite_ai.db*`).

Публичный сервер:
- Поставьте перед контейнером HTTPS-прокси (Caddy, nginx) и в `.env` укажите `ENVIRONMENT=production`. В production cookie получает флаг `Secure`: по обычному HTTP браузер её не примет и беседа не сохранится. Для проверки по HTTP оставьте `ENVIRONMENT=development`.
- Задайте `FORWARDED_ALLOW_IPS` равным IP вашего прокси, чтобы лимиты считались по реальным клиентам.
- Образ запускает **один** воркер: rate limiter и блокировки сессий живут в памяти процесса. Масштабируйте несколькими контейнерами и добавьте `limit_req` на прокси.

Пример Caddy (`Caddyfile`):

```
altoliteai.com {
    reverse_proxy 127.0.0.1:8000
}
```

## Способ 2. Облако (Render / Railway)

### Render — Blueprint

Кнопка: <https://render.com/deploy?repo=https://github.com/Amir3003/AItouragent> (Render прочитает `render.yaml` из корня репозитория).

1. Render Dashboard → **New → Blueprint** → выберите репозиторий.
2. Заполните секреты, помеченные `sync: false`: `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (все необязательны).
3. Blueprint создаст сервис `altolite-ai` на `Dockerfile`, постоянный диск `altolite-ai-data` в `/app/data`, health check `/health` и сгенерирует `SESSION_SECRET_KEY`.

`render.yaml` использует `plan: starter`, потому что постоянные диски есть только на платных тарифах. Диск ограничивает сервис одним экземпляром — это совпадает с архитектурой (rate limiter и блокировки сессий живут в памяти процесса).

**Бесплатный тариф (без диска).** Используйте `render.free.yaml`: в мастере Blueprint укажите путь к файлу `render.free.yaml` либо создайте Web Service вручную (Runtime: Docker, Health Check Path: `/health`) с переменными ниже. Приложение работает и без диска: `/app/data` есть в образе и принадлежит `appuser`. Ограничения бесплатного плана:
- файловая система эфемерна: база `altolite_ai.db` создаётся заново при каждом деплое, рестарте и пробуждении, поэтому заявки и сессии чата в ней не переживают перезапуск — сохраняйте заявки через Telegram;
- сервис засыпает после ~15 минут без трафика, первый запрос после этого идёт 30–60 секунд.

**Переменные окружения для ручного создания сервиса на Render**

| Переменная | Значение |
|---|---|
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | `sqlite:////app/data/altolite_ai.db` |
| `SESSION_SECRET_KEY` | любая случайная строка ≥ 32 символов (`python -c "import secrets; print(secrets.token_hex(32))"`) или кнопка *Generate* |
| `FORWARDED_ALLOW_IPS` | `*` |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | токен бота и id чата менеджера (необязательно) |
| `OPENROUTER_API_KEY` / `GEMINI_API_KEY` | ключ LLM (необязательно; без него работает локальный парсер) |
| `KZT_PER_USD` | `500` (необязательно) |

`PORT` задавать не нужно: Render подставляет его сам, образ слушает `${PORT:-7860}`. На платном плане добавьте **Disk**: mount path `/app/data`, размер от 1 ГБ.

### Railway — деплой из GitHub

1. **New Project → Deploy from GitHub repo** — Railway найдёт `Dockerfile` сам.
2. **Settings → Volumes**: добавьте том с точкой монтирования `/app/data`.
3. **Variables**: `ENVIRONMENT=production`, `DATABASE_URL=sqlite:////app/data/altolite_ai.db`, `FORWARDED_ALLOW_IPS=*`, при необходимости ключи LLM и Telegram. `SESSION_SECRET_KEY` можно не задавать — ключ будет сгенерирован и сохранён на томе.
4. **Settings → Healthcheck Path**: `/health`. **Networking → Generate Domain** даёт публичный HTTPS-адрес.

## Что делает образ

- `python:3.11-slim`, процесс приложения работает от пользователя `appuser` (UID 1000 — так он совпадает с пользователем Hugging Face Spaces), рабочая директория `/app`.
- `docker-entrypoint.sh` стартует от root только чтобы выдать `appuser` права на смонтированный `/app/data` (диски Render и bind-mount Docker создаются от root), при необходимости генерирует `SESSION_SECRET_KEY`, затем понижает привилегии через `setpriv`.
- Запуск: `uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}`, один воркер.
- `HEALTHCHECK` опрашивает `/health` на порту приложения.

## Разработка и тесты

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
pytest -v        # временная БД, боевая не затрагивается
```

Без ключей LLM работает локальный движок, ничего дополнительно настраивать не нужно.

## Image credits

Country backdrops in `static/countries/*.jpg` are landscape photographs from [Unsplash](https://unsplash.com) (free to use under the Unsplash License), resized and compressed for the web. The matching `*.svg` files are offline vector fallbacks. The Altolite AI mark (bird wings forming the letter A) is original artwork (`static/favicon.svg`).
