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

## 10 December 2026 · Phase 3 · Database and security

The working tree was clean at Phase 2 commit `274387a`. The saved Phase 2 transcript and a fresh seven-test run confirmed Python 3.13.16, Django 5.2.20 and the existing dependency pins. No baseline compatibility problem was found.

Added the four domain models and the initial `loans` migration. The Phase 3 design records the relationships, constraints, deletion policy and division between database, model, form and service validation. A public homepage, a separate login page and one role-protected dashboard preserve the agreed navigation. Staff with independent Django admin admission can inspect the domain records through read-only admin. [Phase 3 design decisions](phase-03-design.md)

Codex assisted with model and security implementation, reviewed the role boundary, wrote tests, applied the migration, ran the role command twice, and recorded the actual output. The first test-writing command used the wrong relative path and ran only the baseline suite. Correcting the path yielded the complete suite. Final verification found no missing or pending migrations, zero Django system check issues and 31 passing tests in 1.159 seconds. No application test failures were observed in the complete runs. [Testing record](testing/phase-03/testing-record.md) · [Automated evidence](testing/phase-03/P3-automated-results.txt)

Codex also exercised the guide's fixture and database checks in a disposable SQLite database. Student browser and database results were pending at implementation handoff. The guide uses fictional usernames and interactive password prompts. [Student verification guide](testing/phase-03/manual-verification.md)

### Phase 3 student-discovered 403 defect and correction

The student confirmed that the Student and Staff accounts could sign in and see their roles, invalid credentials were rejected, and an ineligible account received HTTP 403. They found that the error page had no logout control. The dashboard correctly raised `PermissionDenied`, but Django used its generic error page because LapVerify had no `403.html`.

Added a 403 template that inherits the base layout and local Bootstrap. It gives a generic permission message, links to the public homepage, and reuses the authenticated navigation’s CSRF-protected POST logout. The denial page omits the dashboard link and protected details. Django still returns HTTP 403, and the logout endpoint only needs the existing session and CSRF token for this flow. After logout, a dashboard request takes the user to the login form.

The two new regression tests reproduced the missing template and CSRF field before the fix. The full retest from `src` on Python 3.13.16 passed all 33 tests in 1.263 seconds with zero Django system check issues and exit status 0. The 31 existing tests and their assertions were retained. [Actual retest transcript](testing/phase-03/P3-403-retest-results.txt)

The retest used Django’s test client and an in-memory SQLite database. The final review below records the student’s subsequent visual retest and outstanding per-role checks. [Testing record](testing/phase-03/testing-record.md) · [Manual verification guide](testing/phase-03/manual-verification.md)

### 11 December 2026 · Phase 3 final testing review

The student confirmed that the corrected **Access Denied** page was visible and that logging out returned to the public homepage with **Log in** displayed. This closes the reported missing-control defect in the observed flow. The original failure and the Codex regression evidence remain in the testing record. The student’s final automated transcript shows all 33 tests passed in 1.234 seconds with zero Django system check issues, including both 403 regressions. This was a separate run from the earlier Codex retest of 33 tests in 1.263 seconds. [Student final transcript](testing/phase-03/P3-student-403-retest.txt) · [Codex retest](testing/phase-03/P3-403-retest-results.txt)

On 10 December the student passed all eight database checks in disposable SQLite, including four protected deletions and persistence of all four linked records after reopening the shell. The direct ORM fixture left the laptop at its `AVAILABLE` default and the loan at `PENDING_COLLECTION`. The allocation lifecycle service that coordinates these states is scheduled for Phase 4. [Database observations](testing/phase-03/testing-record.md#student-database-evidence--10-december-2026)

The student viewed all four admin lists and the loan detail as Staff. Direct loan add and delete URLs displayed **Access Denied**. The administrator without the Staff role was denied domain access, and `femi` was redirected to Django admin login with an authorisation warning. The additional denial stays unattributed until the account identity is confirmed. Other Staff detail views and write controls, role-specific 403 flows, and the remaining logout and dashboard redirect checks are open for manual verification. [Testing record](testing/phase-03/testing-record.md#remaining-student-browser-checks)

Codex confirmed an applied `loans.0001_initial` migration, no pending migrations, no model drift and zero Django system check issues. Git checks confirmed local environment, runtime, database and cache exclusions. No tracked or eligible untracked file contained the local Django key.

At closeout, the exclusion rules were rechecked and the recorded student results remained the latest evidence received. Phase 3 is ready for commit review. Manual browser sign-off remains open for P3-S01, P3-S05, P3-S06 and P3-S07. [Phase 3 closeout](testing/phase-03/testing-record.md#phase-3-closeout--11-december-2026)

## 11 December 2026 · Phase 4 · Laptop and loan management

The application matched Phase 3 baseline commit `efae5e9`. The working tree already had edits to README and this log, an untracked Phase 3 design document and untracked Phase 3 testing evidence. Codex preserved them. A Python 3.13.16 baseline run passed all 33 tests in 1.215 seconds. Outstanding Phase 3 manual browser checks carry into Phase 6. [Phase 3 testing record](testing/phase-03/testing-record.md)

The dashboard now provides Staff with inventory, laptop details and editing, allocation, and cancellation of eligible pending loans. Students see their own current and historical records. Detail links render the same dashboard with a selected record. Object queries are scoped before lookup, so an inaccessible loan ID produces the same 404 as an absent record. The homepage, authentication, custom 403 and domain admin protections retain their existing behavior.

Forms handle required input, size limits, uniqueness feedback, date validation and selection errors. Authorisation checks enforce access regardless of form contents. The existing schema enforces identifier uniqueness and a single unfinished loan per laptop independently of forms. Services own the multi-record state changes. Allocation claims a laptop with a conditional update as the first transactional statement, verifies current student eligibility, and creates the Pending collection loan with the authenticated Staff actor. Cancellation conditionally closes an eligible pending loan and releases its Reserved laptop in the same transaction. Cancellation requires the absence of inspections and evidence of collection, return, review or closure. Ordinary laptop edits write identification fields and the update timestamp, so stale edits cannot overwrite a concurrent status change.

SQLite serializes writers. Conditional updates and the uniqueness constraint give a competing request either a single valid transition or an explicit rejection. A read-then-save design would have a stale availability window, and `select_for_update()` would provide no SQLite row-level lock. Database lock or write failures roll back and surface a retry message. There is no automatic retry or high-contention performance claim. The competing-request test uses separate SQLite connections. Direct ORM fixtures can still bypass service rules, so the Phase 3 Available/Pending collection fixture remains outside the Phase 4 workflow and is not repaired automatically.

Codex assisted with implementation, regression tests, failure diagnosis and preparing the manual guide. The first full run raised `NameError` because the eligible Student query referenced an omitted `STAFF_ROLE` import. Restoring the import corrected the failure. The final suite passed 47 tests in 1.529 seconds, including all 33 original tests. Django reported no system check issues, no model drift and no pending migrations. Student browser verification was pending at implementation handoff. Collection, returns and inspection workflows remain scheduled for Phase 5. [Automated output](testing/phase-04/P4-automated-results.txt) · [Testing record](testing/phase-04/testing-record.md) · [Student guide](testing/phase-04/manual-verification.md)

### 14 December 2026 · Phase 4 final verification and commit review

The student ran the 47-test suite on 11–12 December. All 47 passed in 1.620 seconds, including the competing allocation requests test, with zero Django system check issues. The earlier Codex run independently passed 47 in 1.529 seconds. That run followed correction of the missing `STAFF_ROLE` import. [Student transcript](testing/phase-04/P4-student-automated-results.txt) · [Codex transcript](testing/phase-04/P4-automated-results.txt)

The student observed duplicate asset-tag rejection, allocation and reservation, scoped Student access, Staff cancellation, availability restored and the cancelled loan retained in Staff history. The foreign loan request returned 404 and the cancellation POST returned 403. The disposable local environment used `DEBUG=True`, which displayed the detailed 404 page. Production must use `DEBUG=False` via `DJANGO_DEBUG=false`. The original registration and edited values, stale-form browser rejection, reappearance in the allocation choices and Student history after cancellation carry into Phase 6. [Student observations and follow-up](testing/phase-04/testing-record.md)

The student submitted HP EliteBook details on a duplicate registration and later saw that description in inventory. Codex reviewed the route, form, view and service write paths, then replayed the sequence through the dashboard endpoints against isolated SQLite. Registering Example Training Laptop and editing it to Example Training Laptop A succeeded. The duplicate was rejected and every persisted field remained equal to the pre-request snapshot. A fresh dashboard still showed Example Training Laptop A. The screenshot discrepancy remains unresolved. The replay is now a regression test, with application code unchanged. [Investigation](testing/phase-04/testing-record.md#duplicate-registration-investigation)

The 14 December Codex retest passed all 48 tests in 1.523 seconds. Rollback coverage confirmed that failed loan creation and failed laptop release preserve the preceding state. The transitions use conditional database updates within atomic transactions. SQLite serializes writes, and a competing writer can receive a retry message. Migration checks confirmed no model drift or pending migrations, and `loans.0001_initial` remained applied. Git exclusions were rechecked and the index had no staged changes. Phase 4 is ready for commit review with the Phase 6 checks recorded. [Actual retest output](testing/phase-04/P4-automated-results.txt)

## 14 December 2026 · Phase 5 · Condition verification and loan completion

The working tree was clean at `00b6f6a`. On Python 3.13.16 and Django 5.2.20, the 48-test baseline passed in 1.697 seconds. The existing loans migration was applied and the model and migration checks passed. The Phase 3 and Phase 4 follow-up checks remain scheduled for Phase 6.

The dashboard uses the existing routes and forms for earlier operations. The new collection, return and review forms are on the selected loan, and maintenance clearance is on the selected laptop. The Student role and scoped loan query govern owner access. Each write independently checks the required role and lifecycle state, and uses POST with CSRF. Collection marks the loan Active and the laptop On loan. Return moves them to Awaiting return review and Under review. Final Staff review closes the loan and sets the laptop Available or Maintenance. Clearing Maintenance leaves the historical decision intact.

Fixed fields for each component make the required five conditions explicit and allow server-side rejection of duplicate keys and unexpected fields. The service validates the complete checklist independently, while database uniqueness protects its stored structure. Completed inspections have no dashboard write or deletion routes, and the read-only admin policy remains in force. Notes and observations use the existing text fields. The comparison reads the two persisted snapshots and joins items by component ID. It reports condition and observation differences separately. A duplicate comparison table would require keeping derived data synchronized, and a severity score would introduce assumptions this workflow does not support. Staff supplies notes containing a letter or digit for a changed condition or Maintenance outcome.

The services start with conditional state changes inside atomic transactions. Later validation or write failures roll back the tentative change. This approach reuses the Phase 4 conditional write pattern and avoids assuming SQLite row-level locks. Tests simulated failures after inspection items were inserted and before the laptop was released. A separate two-connection test confirmed that competing collections left one inspection and a matched loan and laptop. SQLite still serializes writes, and lock errors can require users to retry. No schema change was needed, so clearance uses the existing modification timestamp and has no dedicated audit event.

Codex assisted with implementation, test design, transaction review and the verification procedure. The initial focused run passed all 15 tests. The final full suite passed 63 tests in 1.851 seconds, with zero Django system check issues, no model drift and no pending migrations. No application test failures were observed. The browser guide covers unchanged conditions, changed conditions, maintenance clearance and significant rejections. Student verification was pending at implementation handoff. [Phase 5 design](phase-03-design.md#phase-5-extension) · [Automated evidence](testing/phase-05/P5-automated-results.txt) · [Testing record](testing/phase-05/testing-record.md) · [Manual guide](testing/phase-05/manual-verification.md)

### 14 December 2026 · Phase 5 independent verification and commit review

The student ran 63 automated tests in 2.038 seconds. Both competing-request tests passed and Django reported zero system check issues. In the browser, the student registered and allocated both fictional laptops, observed Reserved and Pending collection, verified the incomplete and `NOT_TESTED` rejections, and observed 403 for Student return and review POSTs. The other-Student collection attempt used the owner's session, so that check remains open. Remaining student checks and screenshots will be collected together after application development. Outstanding Phase 3 and Phase 4 checks remain recorded. [Student transcript](testing/phase-05/P5-student-automated-results.txt) · [Student observations](testing/phase-05/testing-record.md#student-executed-verification)

Codex reviewed the implementation and independently ran both complete workflows through CSRF-enforced Django HTTP clients and headless Chrome on disposable SQLite databases. The unchanged loan closed to Available with zero changed and five unchanged components. The changed loan showed two changed and three unchanged, flagged different observation wording, required review notes and closed to Maintenance. Staff clearance restored availability and preserved the original maintenance review and inspections.

The review uncovered that a Staff POST with `confirmed=no` released the laptop. Django's checkbox widget treated the submitted value as selected, so the service received a true confirmation. A focused test captured the original Availability change. The form now requires the browser's checked value `on`. The negative confirmation test, positive clearance and production error privacy regression passed in the focused retest. [Failure and retest output](testing/phase-05/P5-automated-results.txt)

Independent denial checks preserved the full domain snapshot, including on admin write attempts. Production-mode 403 and 404 responses omitted fixture data and debug details. SQLite triggers forced the final database write to fail during collection, return and review, and each operation rolled back. A separate race exercise yielded one successful return and one successful review across competing requests for each stage. SQLite still serializes writers and users may need to retry lock failures. Inspection and review history remain intact, and clearance has no dedicated audit field.

The final independent suite passed all 65 tests in 1.872 seconds. The existing migration was applied with no drift or pending migrations. Installed packages matched the pins, `pip check` found no broken requirements, and Git exclusions and the eligible-file key scan passed. Phase 5 is ready for commit review with the remaining personal browser checks deferred to the consolidated session. [Testing record](testing/phase-05/testing-record.md) · [Independent verification transcript](testing/phase-05/P5-automated-results.txt)

## 14 December 2026 · Phase 6 · Comprehensive testing and verification

The application baseline was `91c22c9`, with pre-existing README, log, design and Phase 5 evidence changes. All 65 baseline tests passed in 1.902 seconds. Codex traced the requirements to the source and reviewed the Phase 3–5 records before running independent Django and headless Chrome checks on disposable SQLite databases. Both complete condition workflows passed with counts of zero and two changed components. The independent checks also covered the outstanding 403 logout, read-only admin, duplicate identity, stale allocation, restored dropdown, cancelled Student history and foreign collection cases. Original student observations remain separately recorded. [Traceability](testing/phase-06/requirements-traceability.md) · [Integration results](testing/phase-06/P6-integration-results.txt)

A replay of an old maintenance confirmation released a laptop after a later loan had placed it back into Maintenance. The previously checked status was the same across both maintenance decisions. Codex reproduced the defect with two actual loan cycles and added a single targeted regression. Clearance now uses the displayed modification timestamp in the same conditional update that checks status and unfinished loans. Fresh confirmation succeeds, while stale confirmation requires a refresh. The 18 focused tests passed after correction and the final suite passed 66 tests in 1.936 seconds, including all 65 prior tests. [Automated results](testing/phase-06/P6-automated-results.txt)

The local Staff dashboard median was 12.820 ms for 30 laptops and 138 loans and 47.085 ms for 150 laptops and 690 loans. Staff used seven SQL statements at both sizes and Student used four. The prefetched five-component comparison took a 0.024 ms median without database access. Thirty-six two-connection races for allocations, collections and collection versus cancellation each had one success and one guarded rejection. These timings are in-process local measurements. Unpaginated response size grew and production capacity remains untested. [Performance evidence](testing/phase-06/P6-performance-results.txt)

Migration checks showed no drift or pending migrations. Four dependency pins and `pip check` passed. Ignore rules keep local environment files, virtual environments, SQLite and caches out of Git, and no eligible file contained the local Django key. The `DEBUG=False` integration verified generic unauthorised errors. Django's deployment diagnostic still reported the five expected local-setting warnings for HTTPS, HSTS, secure cookies and allowed hosts. The independent evidence supports Phase 6 commit review. The consolidated personal session and screenshots remain pending. [Testing record](testing/phase-06/testing-record.md) · [Consolidated student guide](testing/phase-06/final-student-verification.md)

## 14 December 2026 · Phase 7 · Software quality and critical code review

The reviewed application started at `f60e187` with pending documentation and Phase 5–6 evidence already in the workspace. Codex reviewed the actual allocation, comparison, role and ownership, maintenance clearance and dashboard paths against the design and traceability record. The review records source excerpts, trade-offs and measured limitations and identifies three excerpts for the assessment demonstration. PostgreSQL row locking, stored comparisons or scoring, alternate permission layers, versioning, and an API or service split were evaluated as design options. No alternate infrastructure was added. [Critical code review](review/phase-07/critical-code-review.md)

The 66-test baseline passed in 1.907 seconds. During review, a debug-off regression found that the Student dashboard, Student loan detail, Staff laptop detail and the Staff validation-error rendering had no explicit no-store policy. Codex applied Django's `never_cache` at the shared renderer. All four responses now send `private` and `no-store`. The focused security run passed 18 tests in 1.258 seconds, and the full retest passed 67 in 1.965 seconds. The local smoke ran against the disposable assessment settings and verified both stylesheets, CSRF login, protected headers, generic 404 and logout. [Actual automated and smoke results](review/phase-07/P7-automated-results.txt)

The four installed dependency pins matched, `pip check` passed and migration checks reported no drift or pending migrations. The exclusion and credential checks found no tracked ignored paths or eligible copy of the local Django key. Django's deployment checks still report `security.W004`, `W008`, `W012`, `W016` and `W020` against the localhost settings. The review documents their implications and production actions while retaining the existing development setup. The Phase 6 performance evidence still supports the measured query behaviour and identifies unpaginated response growth. [Quality and security review](review/phase-07/quality-and-security-review.md) · [Priorities and limitations](review/phase-07/limitations-and-recommendations.md)

The unexplained Phase 4 laptop description screenshot remains recorded. Existing student evidence was preserved and no new student passes were attributed. Codex assisted with review, reproduction, retesting and evidence preparation. The cache header observation was added to the consolidated personal guide. [Updated traceability](testing/phase-06/requirements-traceability.md) · [Student guide](testing/phase-06/final-student-verification.md)

## 15 December 2026 · Render Free deployment preparation

The application baseline was `c24024f`. All 67 existing tests passed on Python 3.13.16 and Django 5.2.20 before the deployment changes. The architectural decision is to retain the Django monolith and SQLite locally, with a dedicated Render profile for an encrypted connection to Neon PostgreSQL. Hosting state belongs to PostgreSQL because the Render Free filesystem is ephemeral. Existing SQLite data stays local. WhiteNoise serves collected assets and Gunicorn runs one worker with two threads. [Deployment guide](deployment/render-deployment.md)

The hosted profile requires a strong environment key, PostgreSQL URL and exact Render hostname. It sets debug off, honours the Render HTTPS proxy, redirects insecure requests, sets Secure cookies and enables one hour of HSTS for the host. The five earlier deployment warnings were addressed. Django still reports W005 and W021 because subdomain HSTS and preload are intentionally disabled. The startup script applies existing migrations, configures roles and launches Gunicorn. Initialisation does not recreate accounts or delete records.

Codex added four configuration tests and verified the compatibility of the existing migrations and transactional guards on both database engines. The full suite passed 71 tests in 4.495 seconds on SQLite and 71 in 7.479 seconds on disposable PostgreSQL 17.10 over TLS. Dependency checks and migration checks passed. The build collected application, Bootstrap and admin CSS and a local Gunicorn smoke verified secure cookies, generic errors, protected cache headers, CSRF and a retained loan after startup was repeated. No application workflow or model changes were needed. [Verification results](deployment/render-deployment.md#preparation-verification--15-december-2026)

Codex assisted with configuration, source review and local verification. Live verification and the personal student browser session were pending at preparation handoff. [Student guide](testing/phase-06/final-student-verification.md)

## 16 December 2026 · Final application verification and evidence consolidation

The assessment application is deployed at [LapVerify on Render](https://lapverify.onrender.com/). The student observed deployed revision `2683bf0` and a successful redeployment on 16 December. Codex matched that revision to local `HEAD` and the remote `main`. The public smoke verified the revised homepage and matched its application CSS and Bootstrap files byte for byte to the local build.

The interface commit updates the shared layout, dashboard greeting and role indicator, status styling, login, homepage and Access Denied page. The existing sign-in test now checks the greeting and role for both Staff and Student. The forms retain their actions, POST methods and CSRF fields. Server-side ownership, role checks, admin restrictions, transaction services, cache policy, schemas and deployment settings were outside the interface diff.

The student reported an initial deployment failure during `DJANGO_SECRET_KEY` validation. The hosted profile requires a private, strong random key. The exact rejected key and failing criterion are unavailable. The successful redeployment is the observed hosted retest. The existing missing and unsafe configuration regressions passed independently on both database runs. [Hosted configuration](../src/config/settings_render.py) · [Deployment guide](deployment/render-deployment.md) · [Defects and retests](testing/final/final-testing-summary.md#defects-corrections-and-retests)

The student verified Staff and Student access, the inspection and review workflows, maintenance clearance and read-only Staff access to the admin loan listing on 15–16 December. The unchanged loan closed to Available with 0 changed and 5 unchanged components. The second closed to Maintenance with 2 changed and 3 unchanged. Clearance restored availability while preserving the Maintenance decision. Both assets were Available and both loans Closed after redeployment, with comparison results and review history intact. The student also observed generic errors. The final index records which negative checks still rely on independent evidence. [Student evidence index](testing/final/student-evidence-index.md)

Codex independently ran all 71 tests on SQLite in 4.662 seconds and on disposable PostgreSQL 17.10 over TLS 1.3 in 5.302 seconds. Both runs reported zero ordinary Django system-check issues. Dependencies matched their pins, both engines applied the existing domain migration with no pending migrations or model drift, and static collection and hosted-profile startup passed. `check --deploy` retained the two documented host-only HSTS warnings. The final public requests were read-only and regression tests used disposable databases. [Final results and transcripts](testing/final/final-testing-summary.md#final-independent-results)

The final review consolidates the earlier defect and retest evidence, including the unresolved Phase 4 screenshot observation. The critical review identifies guarded allocation, component matching and stale clearance as the strongest code excerpts for the assessment. Phase 6 timings remain local only. The free hosting plan, SQLite writer serialization, unpaginated Staff dashboard, limited maintenance audit and absence of real university integration bound the demonstration. Codex assisted with automated verification and documentation. Student observations remain separately attributed. [Requirements traceability](testing/final/final-requirements-traceability.md) · [Critical code review](review/phase-07/critical-code-review.md)
