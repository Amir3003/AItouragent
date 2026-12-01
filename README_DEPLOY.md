# Voyage AI — руководство по развёртыванию

**Voyage AI** — ассистент подбора туров: FastAPI-бэкенд, трёхагентный конвейер (извлечение слотов → подбор и расчёт → проверка и ответ), SQLite и лёгкий фронтенд без сборки. Цены в интерфейсе — **индикативные**; итоговый тариф подтверждает менеджер.

## 1. Требования

- Python 3.11+ (или Docker)
- Nginx + Let's Encrypt для публичного домена `voyage-ai.kz`

## 2. Локальный запуск

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # заполните значения; .env в git не попадает
uvicorn main:app --reload --port 8000
```

Без `OPENROUTER_API_KEY` / `GEMINI_API_KEY` работает локальный детерминированный парсер (RU/EN/KK). Ключи включают LLM-извлечение слотов (JSON-режим, строгая Pydantic-валидация, один self-correction retry, circuit breaker).

Тесты: `pytest -v` (используют временную БД, боевая не затрагивается).

## 3. Переменные окружения

| Переменная | Назначение |
|---|---|
| `ENVIRONMENT` | `development` / `production` (в production отключаются `/docs`, `/redoc`, `/openapi.json`, включается HSTS и `Secure`-cookie) |
| `SESSION_SECRET_KEY` | HMAC-ключ cookie сессий, **≥ 32 символов**, обязателен в production: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | `sqlite:///./voyage_ai.db` (путь вне git; для Docker — `sqlite:////data/voyage_ai.db`) |
| `OPENROUTER_API_KEY`, `GEMINI_API_KEY` | необязательно — LLM-провайдеры |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | уведомления о заявках; без них заявка сохраняется со статусом `pending_notification` |
| `KZT_PER_USD` | индикативный курс |
| `ALLOWED_ORIGINS` | список origin через запятую (CORS) |

## 4. Docker

```bash
docker build -t voyage-ai .
docker run -d --name voyage-ai -p 127.0.0.1:8000:8000 \
  --env-file .env -e ENVIRONMENT=production -v voyage_data:/data voyage-ai
```

Контейнер запускает **один** gunicorn-воркер: rate limiter и блокировки сессий живут в памяти процесса. Масштабируйте количеством контейнеров и добавьте `limit_req` в nginx (см. ниже).

## 5. Systemd + Gunicorn (без Docker)

`/etc/systemd/system/voyage-ai.service`:

```ini
[Unit]
Description=Voyage AI
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/voyage-ai
EnvironmentFile=/var/www/voyage-ai/.env
Environment=FORWARDED_ALLOW_IPS=127.0.0.1
ExecStart=/var/www/voyage-ai/.venv/bin/gunicorn main:app \
    --worker-class uvicorn.workers.UvicornWorker --workers 1 \
    --bind 127.0.0.1:8000 --timeout 30 --graceful-timeout 20
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now voyage-ai
```

## 6. Nginx

```nginx
limit_req_zone $binary_remote_addr zone=voyage_api:10m rate=30r/m;

server {
    server_name voyage-ai.kz www.voyage-ai.kz;
    client_max_body_size 64k;

    location /static/ {
        alias /var/www/voyage-ai/static/;
        expires 7d;
        add_header Cache-Control "public";
    }

    location /api/ {
        limit_req zone=voyage_api burst=20 nodelay;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 30s;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Затем `sudo certbot --nginx -d voyage-ai.kz -d www.voyage-ai.kz`.

## 7. Проверка

```bash
curl -s https://voyage-ai.kz/health
```

Ожидаемо: `{"status":"ok","app":"Voyage AI","hotels_total":50}`.

## 8. Эксплуатация

- Каталог отелей заливается в БД один раз (пустая таблица) при старте; схема версионируется через `PRAGMA user_version`.
- Просроченные сессии (TTL 24 ч) удаляются фоновой задачей.
- Заявки: таблица `leads` (`status='new'`, `notification_status` = `pending_notification` / `sent` / `failed`).
- Токен Telegram не попадает в логи; имя и телефон в логах маскируются.
