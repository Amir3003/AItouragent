# syntax=docker/dockerfile:1
# Altolite AI — production image (Render / Railway / any VPS).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    ENVIRONMENT=production \
    DATABASE_URL=sqlite:////app/data/altolite_ai.db

WORKDIR /app

# Unprivileged runtime user (the app process never runs as root).
# UID/GID 1000 on purpose: Hugging Face Spaces starts containers as user 1000, so /app/data is writable there too.
RUN groupadd --system --gid 1000 appuser \
 && useradd --system --uid 1000 --gid appuser --home-dir /app --shell /usr/sbin/nologin appuser

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=appuser:appuser . .

# SQLite lives in /app/data (mount a volume / persistent disk here).
RUN mkdir -p /app/data && chown -R appuser:appuser /app/data \
 && chmod 0755 /app/docker-entrypoint.sh

# 7860 is the Hugging Face Spaces default (app_port in README.md); Render/Railway inject PORT themselves.
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

# The entrypoint fixes ownership of the mounted data dir (Render disks and Docker bind mounts
# are root-owned), provisions SESSION_SECRET_KEY if missing, then drops to `appuser`.
ENTRYPOINT ["/app/docker-entrypoint.sh"]

# ONE worker on purpose: the rate limiter and per-session locks are in-process state.
# ${PORT:-7860}: Hugging Face default; Render/Railway inject PORT; docker-compose pins PORT=8000.
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}"]
