#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
export DJANGO_SETTINGS_MODULE=config.settings_render

python -m pip install -r requirements.txt
# Build the static manifest with the same storage backend used at startup.
python src/manage.py collectstatic --noinput
