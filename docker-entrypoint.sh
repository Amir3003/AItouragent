#!/bin/sh
# Container entrypoint: prepare the data dir, make sure a session secret exists, drop privileges.
set -eu

# Default listening port: Hugging Face Spaces expects 7860 (Render/Railway set PORT, compose pins 8000).
: "${PORT:=7860}"
export PORT
DATA_DIR="${DATA_DIR:-/app/data}"
APP_USER="${APP_USER:-appuser}"
PLACEHOLDER="change-me-to-random-32-bytes-hex"
is_root=0
if [ "$(id -u)" = "0" ] && id "$APP_USER" >/dev/null 2>&1; then
  is_root=1
  APP_UID="$(id -u "$APP_USER")"
  APP_GID="$(id -g "$APP_USER")"   # numeric ids: works whatever the group of the user is called
fi

mkdir -p "$DATA_DIR"
if [ "$is_root" = "1" ]; then
  chown "$APP_UID:$APP_GID" "$DATA_DIR" 2>/dev/null \
    || echo "warning: could not chown $DATA_DIR; SQLite may be read-only" >&2
fi

# No usable SESSION_SECRET_KEY (unset or the .env.example placeholder): generate one once and keep it
# on the persistent volume, so cookies survive restarts and "1-click" deploys need no manual secret.
if [ -z "${SESSION_SECRET_KEY:-}" ] || [ "$SESSION_SECRET_KEY" = "$PLACEHOLDER" ]; then
  SECRET_FILE="$DATA_DIR/.session_secret"
  if [ ! -s "$SECRET_FILE" ]; then
    (umask 077 && python -c "import secrets; print(secrets.token_hex(32))" > "$SECRET_FILE")
    if [ "$is_root" = "1" ]; then chown "$APP_UID:$APP_GID" "$SECRET_FILE" 2>/dev/null || true; fi
  fi
  SESSION_SECRET_KEY="$(cat "$SECRET_FILE")"
  export SESSION_SECRET_KEY
  echo "SESSION_SECRET_KEY not provided: using the generated key stored in $SECRET_FILE" >&2
fi

if [ "$is_root" = "1" ]; then
  exec setpriv --reuid="$APP_UID" --regid="$APP_GID" --init-groups "$@"
fi
exec "$@"
