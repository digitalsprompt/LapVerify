# LapVerify

LapVerify is the Laptop Equipment Loan and Condition Verification System. The Phase 2 project runs locally with Django 5.2 LTS, SQLite, Django templates and locally hosted Bootstrap CSS.

## Local setup

Use the latest Python **3.13.x** release for LapVerify. Phase 2 was verified using Python 3.13.16 and Django 5.2.20 in `.venv/`. All seven automated tests passed, Django reported zero issues, and the database had no pending migrations. The earlier Python 3.15.2 output is retained for comparison. [Python 3.13 retest](docs/testing/phase-02/P2-T07-python313-retest.txt) · [Django 5.2 compatibility](https://docs.djangoproject.com/en/5.2/releases/5.2/#python-compatibility)

On macOS, install the latest available Python 3.13 macOS package from Python.org, then open a new terminal. If the installer did not put `python3.13` on PATH, use `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13` in its place below. [Python releases for macOS](https://www.python.org/downloads/macos/)

From the repository root, create `.venv/` if needed. Use it for the setup and verification commands below.

```sh
python3.13 --version
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

For a fresh setup, create a private root `.env` using the settings named in `.env.example`. This command generates a local key without printing it and preserves any existing file.

```sh
if [ ! -e .env ]; then
  (umask 077 && python - <<'PY'
from pathlib import Path
from django.core.management.utils import get_random_secret_key

example = Path(".env.example").read_text()
with Path(".env").open("x") as env:
    env.write(example.replace("DJANGO_SECRET_KEY=\n", f"DJANGO_SECRET_KEY={get_random_secret_key()}\n"))
PY
  )
fi
```

Keep `DJANGO_DEBUG=true` for local development so Django's development server can serve the static files. Apply the migrations, run the checks and start the server.

```sh
cd src
python manage.py migrate
python manage.py check
python manage.py test -v 2
python manage.py runserver
```

Open [LapVerify](http://127.0.0.1:8000/). The full suite should discover seven tests. [Phase 2 testing record](docs/testing/phase-02/testing-record.md)
