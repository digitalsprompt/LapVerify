#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../src"
export DJANGO_SETTINGS_MODULE=config.settings_render
: "${PORT:?Render must provide PORT}"

python manage.py migrate --noinput
python manage.py configure_roles
exec gunicorn config.wsgi:application --bind "0.0.0.0:$PORT" --workers 1 --threads 2 --timeout 60
