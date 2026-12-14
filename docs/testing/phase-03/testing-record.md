# LapVerify Phase 3 testing record

Python 3.13.16, Django 5.2.20 and SQLite. The clean baseline was `274387a`. Commands, output and exit codes are in the [Codex transcript](P3-automated-results.txt).

## Codex-executed verification

| Test ID | Area | Purpose | Input / Condition | Expected Result | Actual Result | Pass / Fail | What Was Learned | Action Taken |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P3-C01 | Baseline | Confirm a clean, compatible starting point | Git status and HEAD, Python 3.13 evidence, dependency pins and pre-change test run | Clean baseline, matching dependencies and all seven tests pass | Clean at `274387a`. Python 3.13.16, four matching pins and seven passing baseline tests | Pass | The existing runtime and homepage provided a verified baseline | Retained the homepage and its tests |
| P3-C02 | Schema | Verify migration and detect drift | `migrate --noinput`, `showmigrations loans`, `migrate --check`, `makemigrations --check --dry-run` and `check` | Phase 3 migration applied, no outstanding migrations or model changes, zero system issues | `loans.0001_initial` applied. All checks exited 0 and Django reported no issues | Pass | The Phase 2 local database accepts the new schema | Retained the generated migration |
| P3-C03 | Domain integrity | Verify storage, uniqueness, choices and deletion protection | Nine model tests using valid records and prohibited writes | Persist a linked graph and reject invalid data. Allow separate inspection types and terminal loan history | Nine tests passed. Duplicate identifiers, unfinished loans, inspection types and components were blocked. Invalid choices and protected deletions were rejected | Pass | SQLite enforces the structural rules when writes bypass form validation | Retained database constraints and protected relationships |
| P3-C04 | Authentication | Verify login, failures, redirects, session and hashing | Valid and invalid credentials, supplied next destinations, enforced CSRF, GET and POST logout | Valid login redirects to dashboard, invalid login gives feedback, unsafe or missing credentials and logout requests cannot change the session, passwords are hashed | Expected redirects and error responses were observed. POST with a valid token ended the session and GET logout returned 405 | Pass | Built-in authentication and CSRF enforce session operations | Kept Django's login form, logout view and configured hashers |
| P3-C05 | Authorisation and roles | Verify access for Student and Staff, role rejection and ownership | Anonymous, student owner and other student, staff, incompatible roles and repeated role setup | Correct dashboard and ownership decisions. Only the managed staff group gets domain view permissions | Both roles accessed the dashboard, anonymous access redirected, neither or both roles returned 403, and ownership checks matched. The role command ran twice on the local DB and idempotency assertions passed | Pass | Role membership and row ownership solve different access checks | Used the reusable guards and exact group permissions |
| P3-C06 | Admin | Verify the staff-only read boundary | Django admin flag alone, Staff role alone, direct permission, conflicting roles and authorised Staff | Only qualified users may view the four models. Domain writes are denied | Authorised staff could view all four. Ineligible users and write requests were denied | Pass | Django admin admission and the LapVerify role gate are independent | Preserved read-only admin |
| P3-C07 | Full suite | Verify Phase 3 and Phase 2 regressions together | `../.venv/bin/python -Bu manage.py test -v 2` from `src` | All tests pass | 31 discovered and 31 passed in 1.159 seconds, including seven original homepage tests. Exit 0 | Pass | Existing public functionality still passes alongside the new tests | Saved the actual output |
| P3-C08 | Manual guide smoke check | Verify the documented ORM commands | Run both documented shell blocks in separate processes against a disposable on-disk SQLite database | Fixture setup succeeds, records persist and all five prohibited operations are rejected | Four fictional accounts and linked records were created. A new process found the records and all five operations were rejected | Pass | The setup and persistence instructions are executable | Captured the run without creating accounts in the student's local database |

## Student-executed verification

The table records student observations reported through 11 December 2026. Use the [manual verification guide](manual-verification.md) for outstanding checks.

| Test ID | Area | Purpose | Input / Condition | Expected Result | Actual Result | Pass / Fail | What Was Learned | Action Taken |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P3-S01 | Dashboard | Verify unauthenticated entry | Open `/dashboard/` in a clean session | Redirect to login | Pending | Pending | Pending | Awaiting student verification |
| P3-S02 | Login | Verify student access | Sign in as `femi` | Dashboard displays username and Student role | Student reported successful login and correct role display | Pass | Student role is displayed after login | Recorded initial observation |
| P3-S03 | Login | Verify staff access | Sign in as `staff` | Dashboard displays username and Staff role | Student reported successful login and correct role display | Pass | Staff role is displayed after login | Recorded initial observation |
| P3-S04 | Login | Verify rejection of invalid credentials | Submit an incorrect password | Credentials are rejected | Student confirmed rejection | Pass | Invalid credentials are rejected | Recorded initial observation |
| P3-S05 | Access | Verify denial and session exit | Sign in with an ineligible account | Dashboard returns HTTP 403 with a visible logout control | Originally received HTTP 403 with no visible logout control. After correction, the student visually verified **Access Denied** and used logout to reach the public homepage with **Log in** visible | Defect reproduced and correction visually verified. Per-role browser coverage pending | The corrected page provides a way to end the session | Preserve both observations and confirm the complete flow separately for each ineligible role |
| P3-S06 | Logout | Verify method restriction and access after logout | Visit logout URL directly, then use the button | GET returns 405, POST ends session, dashboard redirects to login | The student observed the public homepage with **Log in** after logout from the corrected 403 page | Partial | The visible end-of-session result was confirmed | Direct GET, browser POST/status evidence, and dashboard redirect after logout remain unconfirmed manually |
| P3-S07 | Staff-only admin | Verify read access and role gates | Staff, administrator, Student and ineligible accounts | Staff can read domain data. Writes and access by ineligible roles are denied | Staff viewed all four lists and loan details. Direct loan add and delete URLs displayed **Access Denied**. The administrator without Staff role was denied domain access. `femi` was redirected to Django admin login with an explicit authorisation warning. A further account saw **Access Denied**, with identity unconfirmed | Partial | Django admin admission and LapVerify domain access are separate | Confirm the unidentified account, remaining role-specific checks, and other detail pages and controls |
| P3-S08 | Integrity | Verify persistence and database guards | P3-DB01 through P3-DB08 in disposable SQLite | Linked records persist and prohibited operations are rejected | All eight checks passed on 10 December 2026 | Pass | Direct ORM operations confirmed persistence, uniqueness and deletion protection | Retain the observations below |

An initial shell command used paths relative to the repository root while already in `src/`, so neither new test file was written and the runner executed only the original seven tests. Correcting the paths produced the 31-test suite. No application assertion failed in the complete runs.

## 10 December 2026 · 403 correction retest

The dashboard raised `PermissionDenied` after authenticating the user and rejecting their application role. With no project `403.html`, Django displayed its generic error page without LapVerify navigation or a way to end the session directly.

The custom `403.html` extends `base.html`, inherits local Bootstrap, and displays a generic explanation and a public homepage link. It hides the dashboard navigation link on the denial page and reuses the shared authenticated logout form. Django’s permission-denied handler renders it with HTTP 403. The template displays no exception details or protected records. Logout uses Django’s CSRF-protected POST endpoint, which is independent of application group membership and redirects to the public homepage.

Both new regression tests reproduced the defect. After the fix, `../.venv/bin/python -Bu manage.py test -v 2` from `src` passed all 33 tests in 1.263 seconds on Python 3.13.16. Django reported zero system check issues and the command exited 0. The original 31 tests and their assertions were preserved. The new tests cover the denied response and its contents, the redirect from login for an authenticated denied user, and logout for both ineligible account types with enforced CSRF. [Actual retest transcript](P3-403-retest-results.txt)

The automated checks used Django’s test client and an in-memory SQLite database. The student separately confirmed the corrected page and the visible logout outcome, as recorded under P3-S05 and P3-S06.

## Student database evidence · 10 December 2026

All eight checks passed against the disposable SQLite database.

| Test ID | Student-observed result |
| --- | --- |
| P3-DB01 | Retrieved laptop ID 1, `P3-MANUAL-001`, Example Training Laptop, `AVAILABLE`. |
| P3-DB02 | Duplicate asset tag raised `IntegrityError`. Count remained 1. |
| P3-DB03 | Loan ID 1 linked `P3-MANUAL-001` to `femi` as student and `staff` as creator. Status was `PENDING_COLLECTION`. |
| P3-DB04 | A second unfinished loan raised `IntegrityError`. Count remained 1. |
| P3-DB05 | A duplicate collection inspection raised `IntegrityError`. Count remained 1. |
| P3-DB06 | A duplicate inspection component raised `IntegrityError`. Count remained 1. |
| P3-DB07 | Deleting the referenced laptop, student, loan and inspection raised four `ProtectedError` exceptions. |
| P3-DB08 | After reopening the Django shell, the laptop, loan, inspection and item IDs were all still 1. The original linked records and condition values were retrieved. |

The direct ORM fixture left the laptop `AVAILABLE` while its loan was `PENDING_COLLECTION`. These are the model defaults. The allocation lifecycle service that coordinates those states is scheduled for Phase 4. [Phase 3 design](../../phase-03-design.md)

## Student-executed automated evidence

The earlier student run passed 31 tests in 1.249 seconds. The final student retest discovered and passed all 33 tests in 1.234 seconds, including both 403 regression tests. The final transcript reports a successful application of `loans.0001_initial` to the in-memory test database, an `OK` result and zero Django system check issues. The transcript omits the invocation and Python version. The separate Codex 403 retest passed 33 tests in 1.263 seconds on Python 3.13.16. [Student initial run](P3-student-automated-results.txt) · [Student final retest](P3-student-403-retest.txt) · [Codex retest](P3-403-retest-results.txt)

## Final Codex verification · 11 December 2026

From `src` using the Python 3.13.16 virtual environment, `manage.py check` reported zero issues, `makemigrations --check --dry-run` reported no changes, `migrate --check` exited successfully, and `showmigrations loans` confirmed `0001_initial` was applied. These checks ran without applying migrations.

Git ignore checks confirmed exclusions for local environment files, both virtual environments, SQLite files and sidecars, and Python caches. `.env.example` is tracked. Scanning tracked and eligible untracked files found no excluded artifacts or copy of the local Django secret key. The index had no staged changes.

## Remaining student browser checks

Carry these open Phase 3 browser checks into Phase 6.

- **P3-S01 and P3-S06:** Confirm the clean-session dashboard redirect, direct GET logout returning 405, the logout POST in Network, and the dashboard redirect after logout.
- **P3-S05:** Confirm the corrected denial and logout flow separately as `demo_unauthorised` and `demo_conflict`. The reported visual retest verifies the corrected page and logout landing, with per-role results, the homepage link and the full post-logout redirect sequence still to document.
- **P3-S07:** Confirm which account produced the additional denial. Keep the no-role and conflicting-role admin outcomes pending individually until each is identified. Staff detail views for laptop, inspection and inspection item and the absence of write controls across the admin pages remain unreported. The observed direct add and delete denials concerned loans.

## Phase 3 closeout · 11 December 2026

Phase 3 is ready for commit review on the evidence received. The latest student report is the one documented above. It confirms all eight database checks and the observed 403 logout correction. The saved student automated transcript confirms 33 passing tests. Full manual browser sign-off remains open for P3-S01, P3-S05, P3-S06 and P3-S07. The unidentified admin denial remains an observation without a role-specific result. The repository exclusions were rechecked at closeout.

## Phase 6 verification cross-reference

Codex independently verified the clean-session redirect, logout with CSRF for both denied roles, and all four read-only admin details. The unidentified earlier personal denial remains unattributed. The original student database and browser evidence remains recorded above. Remaining personal checks are pending for the consolidated session. [Independent testing](../phase-06/testing-record.md) · [Final student guide](../phase-06/final-student-verification.md)
