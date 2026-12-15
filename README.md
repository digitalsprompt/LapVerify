# LapVerify

LapVerify is the Laptop Equipment Loan and Condition Verification System. It runs locally with Django 5.2 LTS, SQLite, Django templates and locally hosted Bootstrap CSS.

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
python manage.py configure_roles
python manage.py check
python manage.py test -v 2
python manage.py runserver
```

Open the public homepage at `http://127.0.0.1:8000/`. The login page is at `/login/` and the protected dashboard is at `/dashboard/`. Configure roles after migration. The command sets Phase 3 permissions on the Student and Staff groups and keeps existing memberships.

The final Phase 3 run passed 33 tests. The remaining Phase 3 browser checks carry into Phase 6. [Phase 3 design](docs/phase-03-design.md) · [Student verification guide](docs/testing/phase-03/manual-verification.md) · [Phase 3 testing record](docs/testing/phase-03/testing-record.md) · [Phase 2 testing record](docs/testing/phase-02/testing-record.md)

## Phase 4 dashboard

Staff can register and edit laptop identifiers and descriptions, check inventory, allocate an available laptop to an active Student, and cancel an eligible pending collection loan. Students can view their own current and historical loans. An expected return date of today is valid. Use the dashboard for operational writes. Django admin domain pages retain their read-only policy.

Forms validate submitted fields and display feedback. Server-side authorisation checks roles and scopes loan queries to the authenticated Student. Database constraints enforce identifier uniqueness and prevent more than one unfinished loan for a laptop. The transactional loan services coordinate laptop and loan statuses and roll back if either write fails.

The student passed all 47 Phase 4 automated tests. The independent Python 3.13 commit review passed 48 tests after adding the duplicate-registration regression. The testing record details the student browser results and the remaining Phase 6 checks. Run it in the disposable test database using the manual guide. [Phase 4 manual guide](docs/testing/phase-04/manual-verification.md) · [Testing record](docs/testing/phase-04/testing-record.md) · [Automated output](docs/testing/phase-04/P4-automated-results.txt)

## Phase 5 condition verification

Students open their own pending loan from the dashboard and complete the five-component collection inspection. Staff records the return, checks the side-by-side comparison, and closes the loan with an explicit **Available** or **Maintenance** outcome. Review notes are required when any recorded condition changes or Staff selects Maintenance. Observation differences are flagged separately.

Collection takes the loan and laptop to **Active** and **On loan**. Return takes them to **Awaiting return review** and **Under review**. Staff can clear Maintenance from the laptop detail after confirming suitability for reuse. Original inspection records and the final review remain visible in loan history.

The student passed all 63 Phase 5 tests. The independent Python 3.13 review passed all 65 tests after adding two regressions. Phase 5 uses the existing schema. Some student browser checks are recorded, and the remaining checks are deferred to the consolidated verification session. [Disposable browser guide](docs/testing/phase-05/manual-verification.md) · [Testing record](docs/testing/phase-05/testing-record.md) · [Automated output](docs/testing/phase-05/P5-automated-results.txt)

## Assessment verification

The Phase 7 suite passed 67 tests on Python 3.13.16. The independent quality review and consolidated student guide capture separate evidence. Use the disposable localhost instance for the personal browser session. Public deployment still requires the production transport, host and cookie settings documented in the security review. [Critical review](docs/review/phase-07/critical-code-review.md) · [Security and quality review](docs/review/phase-07/quality-and-security-review.md) · [Student guide](docs/testing/phase-06/final-student-verification.md)

## Hosted assessment deployment

LapVerify has a separate Render settings profile for TLS PostgreSQL on Neon and WhiteNoise static serving. The hosted preparation was verified locally on SQLite and isolated PostgreSQL. Follow the deployment guide to configure the free services, provision fictional accounts and verify the hosted instance. Local development and disposable testing continue to use SQLite. [Render and Neon deployment guide](docs/deployment/render-deployment.md)
