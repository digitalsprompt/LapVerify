# LapVerify

LapVerify is the Laptop Equipment Loan and Condition Verification System. Staff allocate laptops and review their condition after return. Students record collection condition and can view their own loan history. [Open the hosted assessment demonstration](https://lapverify.onrender.com/)

## Local setup

Use the extracted `LapVerify` directory as the project root. The local setup uses `config.settings` and SQLite, and needs no Render account or Neon database connection. Start in a fresh terminal without hosted environment settings.

Use the latest Python **3.13.x** release for LapVerify. Phase 2 was verified using Python 3.13.16 and Django 5.2.20 in `.venv/`. All seven automated tests passed, Django reported zero issues, and the database had no pending migrations. The earlier Python 3.15.2 output is retained for comparison. [Python 3.13 retest](docs/testing/phase-02/P2-T07-python313-retest.txt) · [Django 5.2 compatibility](https://docs.djangoproject.com/en/5.2/releases/5.2/#python-compatibility)

### macOS setup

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

Keep `DJANGO_DEBUG=true` for local development so Django's development server can serve the static files. Apply the migrations, configure the application roles and run the checks and tests.

```sh
cd src
python manage.py migrate --settings=config.settings
python manage.py configure_roles --settings=config.settings
python manage.py check --settings=config.settings
python manage.py test --settings=config.settings -v 2
```

#### Create local demonstration accounts

On a fresh SQLite database, run the following once from `src` with `.venv` active. Choose two distinct passwords when prompted. They are entered privately and Django stores their hashes.

```sh
python manage.py shell --settings=config.settings -c '
from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

users = get_user_model().objects
student = users.create_user(username="demo_student", password=getpass("Student password: "))
student.groups.add(Group.objects.get(name="Student"))
staff = users.create_user(username="demo_staff", password=getpass("Staff password: "), is_staff=True)
staff.groups.add(Group.objects.get(name="Staff"))
'
```

The Staff account can view the read-only domain records in Django admin. Its Staff group gives it access to the operational dashboard. Start the local server from `src`.

```sh
python manage.py runserver --settings=config.settings
```

Open the public homepage at `http://127.0.0.1:8000/`. The login page is at `/login/` and the protected dashboard is at `/dashboard/`. Sign in as `demo_staff` to register and allocate a fictional laptop to `demo_student`, then sign in as the Student to begin collection. Use the Staff account again for return and review. The admin page is at `/admin/`.

The application role command configures Student and Staff group permissions and keeps existing memberships.

The final Phase 3 run passed 33 tests. The remaining Phase 3 browser checks carry into Phase 6. [Phase 3 design](docs/phase-03-design.md) · [Student verification guide](docs/testing/phase-03/manual-verification.md) · [Phase 3 testing record](docs/testing/phase-03/testing-record.md) · [Phase 2 testing record](docs/testing/phase-02/testing-record.md)

### Windows PowerShell setup

Install Python 3.13.x using the [official Windows installer](https://www.python.org/downloads/windows/). Include the Python Launcher (`py`) and pip. Open a new PowerShell terminal in the extracted `LapVerify` project directory in your user folder. [Python on Windows](https://docs.python.org/3.13/using/windows.html)

#### Create the virtual environment and install dependencies

```powershell
py -3.13 --version
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

The commands use the virtual environment's Python executable directly. They work independently of the optional PowerShell activation script below. If script execution is restricted, continue using the direct executable in the remaining commands. [Python virtual environments](https://docs.python.org/3.13/library/venv.html)

```powershell
.\.venv\Scripts\Activate.ps1
```

#### Create a private local environment file

From the project root, run the following PowerShell block. It reads `.env.example`, generates a random Django secret key without displaying it and preserves any existing `.env`. Keep the generated file private. It enables `DJANGO_DEBUG=true` for local development.

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
@'
from pathlib import Path
from django.core.management.utils import get_random_secret_key

example = Path('.env.example').read_text(encoding='utf-8')
with Path('.env').open('x', encoding='utf-8') as env:
    env.write(example.replace('DJANGO_SECRET_KEY=\n', f'DJANGO_SECRET_KEY={get_random_secret_key()}\n'))
'@ | .\.venv\Scripts\python.exe -
}
```

#### Configure the local SQLite database and run tests

The `config.settings` profile uses SQLite at `src/db.sqlite3`. Django creates this database when the migrations are applied. Run the following from the project root. These commands switch to `src` and use the Python executable in the parent directory's virtual environment.

```powershell
Set-Location src
..\.venv\Scripts\python.exe manage.py migrate --settings=config.settings
..\.venv\Scripts\python.exe manage.py configure_roles --settings=config.settings
..\.venv\Scripts\python.exe manage.py check --settings=config.settings
..\.venv\Scripts\python.exe manage.py test --settings=config.settings -v 2
```

The expected automated suite contains **71 tests**. The test runner uses a separate test database. The role command creates the Student and Staff groups with their application permissions.

#### Create local demonstration accounts

On a fresh database, open Django's interactive Python shell from `src`.

```powershell
..\.venv\Scripts\python.exe manage.py shell -i python --settings=config.settings
```

Enter the following Python commands **one line at a time**. When either password prompt appears, enter a distinct password of your choice before entering the next command. Django stores the password hashes.

```python
from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
users = get_user_model().objects
student = users.create_user(username='demo_student', password=getpass('Student password: '))
student.groups.add(Group.objects.get(name='Student'))
staff = users.create_user(username='demo_staff', password=getpass('Staff password: '), is_staff=True)
staff.groups.add(Group.objects.get(name='Staff'))
exit()
```

The `demo_staff` account can also view the read-only domain records in Django admin. Both accounts use the local database.

#### Start the application

From `src`, run the development server and leave the PowerShell terminal open.

```powershell
..\.venv\Scripts\python.exe manage.py runserver --settings=config.settings
```

Open the following pages in a browser.

- Homepage [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- Login [http://127.0.0.1:8000/login/](http://127.0.0.1:8000/login/)
- Django administration [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)

Sign in as `demo_staff` to register and allocate a fictional laptop to `demo_student`. Sign in as the Student to complete collection, then use Staff for return and review. Press `Ctrl+C` in PowerShell to stop the server.

The Windows commands have been reviewed for PowerShell compatibility. The recorded fresh-installation verification was performed on macOS. Windows execution remains unverified.

## Phase 4 dashboard

Staff can register and edit laptop identifiers and descriptions, check inventory, allocate an available laptop to an active Student, and cancel an eligible pending collection loan. Students can view their own current and historical loans. An expected return date of today is valid. Use the dashboard for operational writes. Django admin domain pages retain their read-only policy.

Forms validate submitted fields and display feedback. Server-side authorisation checks roles and scopes loan queries to the authenticated Student. Database constraints enforce identifier uniqueness and prevent more than one unfinished loan for a laptop. The transactional loan services coordinate laptop and loan statuses and roll back if either write fails.

The student passed all 47 Phase 4 automated tests. The independent Python 3.13 commit review passed 48 tests after adding the duplicate-registration regression. The testing record details the student browser results and the remaining Phase 6 checks. Run it in the disposable test database using the manual guide. [Phase 4 manual guide](docs/testing/phase-04/manual-verification.md) · [Testing record](docs/testing/phase-04/testing-record.md) · [Automated output](docs/testing/phase-04/P4-automated-results.txt)

## Phase 5 condition verification

Students open their own pending loan from the dashboard and complete the five-component collection inspection. Staff records the return, checks the side-by-side comparison, and closes the loan with an explicit **Available** or **Maintenance** outcome. Review notes are required when any recorded condition changes or Staff selects Maintenance. Observation differences are flagged separately.

Collection takes the loan and laptop to **Active** and **On loan**. Return takes them to **Awaiting return review** and **Under review**. Staff can clear Maintenance from the laptop detail after confirming suitability for reuse. Original inspection records and the final review remain visible in loan history.

The student passed all 63 Phase 5 tests. The independent Python 3.13 review passed all 65 tests after adding two regressions. Phase 5 uses the existing schema. Some student browser checks are recorded, and the remaining checks are deferred to the consolidated verification session. [Disposable browser guide](docs/testing/phase-05/manual-verification.md) · [Testing record](docs/testing/phase-05/testing-record.md) · [Automated output](docs/testing/phase-05/P5-automated-results.txt)

## Hosted assessment deployment

LapVerify is a Python 3.13 and Django 5.2 LTS monolith. It uses the Django ORM, server-rendered templates, locally bundled Bootstrap 5 and one dashboard for Staff and Students. The final interface greets signed-in users by username and shows their application role. Local development uses SQLite. On Render Free, HTTPS terminates at the edge, Gunicorn runs Django, WhiteNoise serves versioned static assets, and Neon PostgreSQL stores the demonstration data over TLS. [Architecture and deployment guide](docs/deployment/render-deployment.md)

The student observed revision `2683bf0` on Render and verified that the demonstration history survived redeployment on 16 December 2026. Render Free can delay the first request after inactivity. The web service has an ephemeral filesystem, free-tier quotas, and a single instance. The hosted database holds the persistent records. [Render Free limits](https://render.com/docs/free) · [Final student evidence](docs/testing/final/student-evidence-index.md)

## Assessment verification

The final independent runs passed **71/71 tests on SQLite in 4.662 seconds** and **71/71 on isolated PostgreSQL in 5.302 seconds**. The student separately verified both complete hosted loan workflows, role-specific access, and retained inspection and review history after redeployment. The final evidence records the remaining personal checks and links to the original phase records. [Final testing summary](docs/testing/final/final-testing-summary.md) · [Requirements traceability](docs/testing/final/final-requirements-traceability.md) · [Critical code review](docs/review/phase-07/critical-code-review.md)
