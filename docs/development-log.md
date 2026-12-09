# LapVerify development log

## 8 December 2026 · Phase 2 · Django project setup

### Defects, causes and corrections

| Finding | Root cause | Correction and retest |
| --- | --- | --- |
| Django discovered zero tests | `loans/tests.py` contained only a `TestCase` import and a scaffold comment. Django registered `loans.apps.LoansConfig` and Python imported the expected module. The package initialisers were present, and there was no competing test module. | Added three discoverable `TestCase` methods. The first run discovered all three. Two passed and the welcome assertion failed against the old heading. Updating the heading fixed the failure. |
| The homepage omitted the welcome text | `home.html` displayed only “LapVerify”. | Changed the heading to “Welcome to LapVerify” and retained its inheritance from `base.html`. The existing root route and view worked as configured. |
| The stylesheet returned HTTP 200 with an empty body | `src/static/css/style.css` was zero bytes on disk. Django’s static directory was configured correctly. Bootstrap was absent from the base template. | Added the local stylesheet rules, included Bootstrap 5.3.8 before the application stylesheet, and used Bootstrap’s container and spacing classes in the base template. Both CSS files returned non-empty bodies in live checks. |
| Local settings were hard-coded | The project already pinned `python-dotenv`, but settings did not load it and the environment files were empty. | Settings now load the project-root `.env`. Existing process variables take precedence. A missing `DJANGO_SECRET_KEY` raises a configuration error, and debug is disabled if unspecified. Generated a local-only key and verified that `.env.example` contains no key. |
| Local files were not excluded from version control | There was no Git repository and `.gitignore` was empty. | Added ignore rules and initialised local Git on `main`. Verified that Git ignores the virtual environment, SQLite database and sidecars, environment files, and Python caches. The example file is eligible for tracking. The index is empty, and no commit was created. |

Bootstrap is served from Django’s static directory so the homepage can load without a CDN connection. The downloaded CSS matched the published SHA-384 digest. The optional source-map reference was removed because the map is not shipped. The MIT license is included with the asset. This page only uses Bootstrap’s CSS. [Bootstrap download documentation](https://getbootstrap.com/docs/5.3/getting-started/download/)

### Verification

The existing environment ran Python 3.15.2 and Django 5.2.20. The installed package pins matched `requirements.txt`, and `pip check` found no broken requirements.

| Check | Observed result |
| --- | --- |
| `python manage.py migrate` | Exited successfully. The existing local SQLite database had no pending migrations. |
| `python manage.py check` | Zero issues. |
| `python manage.py test loans -v 2` | Three discovered and three passed after the heading correction. Initially, the new suite returned two passes and one failure. |
| `python manage.py test -v 2` | Three discovered and three passed. |
| `python manage.py migrate --check` | Exited successfully. Both test runs applied the built-in migrations to a fresh in-memory SQLite test database. A separate clean project copy applied all 18 migrations to a new on-disk SQLite database. |
| Temporary Django development server | The homepage returned HTTP 200 with the welcome heading. The application stylesheet returned HTTP 200 with 60 bytes. Bootstrap returned HTTP 200 with 232,066 bytes. Both responses had a CSS content type. `/admin/` redirected to the built-in admin login as expected. |
| Headless Chrome | Loaded the homepage and successfully requested both stylesheets from the local development server. |
| Environment checks | Confirmed that settings loaded the local key, `.env` permissions were `0600`, an absent or empty key was rejected, and a process setting overrode `DJANGO_DEBUG` from `.env`. No key values were printed. |
| Git checks | `git check-ignore -v` confirmed the ignore rules. `git ls-files` returned an empty index. Files eligible for tracking were checked for copies of the generated local key. None were found. |

The first live check was blocked by the execution sandbox’s loopback bind restriction. The approved retry used a temporary server bound to `127.0.0.1` and an isolated browser profile. The server was stopped after verification.

### Reproducing the checks

For a fresh checkout, create the virtual environment with `python3 -m venv venv` and install the pinned requirements with `./venv/bin/python -m pip install -r requirements.txt`. Use `.env.example` as the template for a root `.env`, and set `DJANGO_SECRET_KEY` to a unique Django-generated or cryptographically random value. Enable `DJANGO_DEBUG` for local static serving. The current workspace already has its own ignored `.env`.

Run from the project root with the local environment configured.

```sh
source venv/bin/activate
cd src
python manage.py migrate
python manage.py check
python manage.py test loans -v 2
python manage.py test -v 2
python manage.py runserver
```

Open `http://127.0.0.1:8000/` for the homepage. Release and deployment checks are outside Phase 2.

### Lessons learned and AI assistance

A zero-issue Django system check can coexist with zero tests. Check test discovery counts, and confirm that a new assertion fails against the defect before retesting the correction. A successful HTTP status also tells you little about an asset’s contents. Check the file on disk and the response body.

Codex assisted with repository inspection, diagnosis, the test and setup changes, and execution of the verification commands recorded above. The tests use the existing Django view and templates. All work is available locally for student review before any commit.

### Phase 2 manual testing follow-up

During personal manual testing, the student confirmed that the homepage loaded and displayed “Welcome to LapVerify”. The navigation bar and application description from the Phase 2 design were missing. Inspection showed that `base.html` had no navigation markup and `home.html` contained only the heading, so it also lacked the requested slogan.

Added a LapVerify navigation link to the homepage in `base.html` and added the description and slogan below the existing heading in `home.html`. The layout uses the existing local Bootstrap stylesheet and its responsive container. The existing application stylesheet required no edits.

Codex added automated checks for the navigation, description, slogan, and local Bootstrap link. Before the template corrections, the full suite found seven tests. Four passed and the three missing-content tests failed. After the corrections, `../venv/bin/python -B manage.py test -v 2` from `src` found seven tests and all seven passed. Django reported zero system check issues, and `findstatic` resolved both local stylesheets. The follow-up retest covered rendered HTML and static discovery.

### 9 December 2026 · Phase 2 evidence review

Codex consolidated student reports and Codex-executed checks in the [Phase 2 testing record](testing/phase-02/testing-record.md). The full suite passed all seven tests again. Django reported zero issues and no pending migrations. A temporary Django server and headless Chrome verified the corrected homepage and both local stylesheets. Git exclusions and the empty index were also confirmed. At that point the student browser retest result had not yet been supplied.

### 9 December 2026 · Phase 2 student verification and runtime review

The student confirmed that the corrected homepage displayed all required elements and styling on 8 December. Their P2-T01 through P2-T07 results also record a clean system check, 18 successful migrations, successful stylesheet responses, an invalid URL returning 404 followed by a homepage 200, and seven tests passing in 0.010 seconds. The student displayed the Git ignore rules in P2-T08. Codex then verified the exclusions and empty index from the repository root.

Codex reran the complete suite on the existing Python 3.15.2 environment. All seven tests passed in 0.009 seconds, with zero Django system check issues. The capture preserves the pre-existing transcript of unknown authorship and labels the new output separately from the student's reported result. [P2-T07 test output](testing/phase-02/P2-T07-automated-results.txt)

Django 5.2 officially supports Python through 3.14. The preferred interpreter for LapVerify is Python 3.13. No local Python 3.13 interpreter was found on PATH or in the usual macOS or version-manager locations. The existing virtual environment was preserved. The [README](../README.md) documents installation and a separate `.venv/` setup. Functional acceptance is verified, and a fresh install and test run on Python 3.13 remain pending. [Django 5.2 Python compatibility](https://docs.djangoproject.com/en/5.2/releases/5.2/#python-compatibility)

### Phase 2 Python 3.13 compatibility retest

The student installed Python 3.13 and created `.venv/`. Codex confirmed the environment used Python 3.13.16 and Django 5.2.20. All four packages matched `requirements.txt`, and `pip check` found no broken requirements. Django reported zero system check issues. The local database showed all 18 built-in migrations applied and `migrate --check` exited successfully. The test runner applied the migrations to its in-memory SQLite database and passed all seven tests in 0.009 seconds. [Python 3.13 retest transcript](testing/phase-02/P2-T07-python313-retest.txt)

Codex verified that Git ignores both environment directories, the local database and sidecars, and environment secrets. The index was empty and the eligible files contained neither a SQLite database nor the local Django key. The original `venv/` and [Python 3.15 test evidence](testing/phase-02/P2-T07-automated-results.txt) were preserved. The preferred-runtime check is complete, and Phase 2 is ready for review.
