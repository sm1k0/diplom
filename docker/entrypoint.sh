#!/bin/sh
set -e

cd /app

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings}"

if [ "${WAIT_FOR_DB:-1}" = "1" ]; then
  python - <<'PY'
import os
import sys
import time

import psycopg2

host = os.getenv("DB_HOST", "127.0.0.1")
port = int(os.getenv("DB_PORT", "5432"))
name = os.getenv("DB_NAME", "tusk_manager")
user = os.getenv("DB_USER", "postgres")
password = os.getenv("DB_PASSWORD", "")
max_attempts = int(os.getenv("DB_WAIT_MAX_ATTEMPTS", "30"))
sleep_seconds = float(os.getenv("DB_WAIT_SLEEP", "2"))

for attempt in range(1, max_attempts + 1):
    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            dbname=name,
            user=user,
            password=password,
            connect_timeout=3,
        )
        conn.close()
        print("Database is ready")
        break
    except Exception as exc:
        if attempt >= max_attempts:
            print(f"Database unavailable after {max_attempts} attempts: {exc}", file=sys.stderr)
            sys.exit(1)
        print(f"Waiting for database ({attempt}/{max_attempts})...")
        time.sleep(sleep_seconds)
PY
fi

if [ "${SKIP_MIGRATIONS:-0}" != "1" ]; then
  python manage.py migrate --noinput
fi

if [ "${SKIP_COLLECTSTATIC:-0}" != "1" ]; then
  python manage.py collectstatic --noinput
fi

exec daphne -b 0.0.0.0 -p "${PORT:-8000}" config.asgi:application
