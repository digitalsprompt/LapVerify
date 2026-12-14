# LapVerify Phase 4 testing record

The Phase 3 baseline was commit `efae5e9`. README and development log edits, the Phase 3 design document, and Phase 3 testing evidence were already in the working tree. This implementation preserves that work. The outstanding Phase 3 browser checks carry into Phase 6. [Phase 3 record](../phase-03/testing-record.md)

## Codex-executed automated verification

The commands ran from `src` using Python 3.13.16 and the existing `.venv`. The transcript contains the baseline, the genuine initial failure and the final results. [Actual automated output](P4-automated-results.txt)

| Test ID | Area | Purpose | Input or condition | Expected result | Actual result | Pass or fail | What was learned | Action taken |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P4-C01 | Baseline | Confirm the starting suite | `efae5e9` before functionality edits | 33 tests pass | 33 passed in 1.215 s | Pass | The existing baseline was reproducible | Kept the original test files and assertions |
| P4-C02 | Laptop forms | Verify valid writes and invalid input | Staff registration, update, duplicate identifiers, whitespace and overlong values | Valid changes persist and status stays service-controlled | Registration defaulted to Available. Editing preserved Reserved. Invalid input and unknown details were rejected | Pass | Field validation and explicit update fields protect different parts of the write | Kept lifecycle status out of the form and SQL update |
| P4-C03 | Allocation | Verify eligibility, dates, and reservation | Available and unavailable laptops, unfinished loan, invalid accounts and IDs, past and current dates, replay | Eligible request records Staff actor, creates Pending collection and reserves laptop | Today was accepted. Invalid requests and repeated submission were rejected. Authenticated actor and correct status were recorded | Pass | A stale or tampered form cannot allocate an ineligible resource | Revalidated eligibility in the service |
| P4-C04 | Cancellation | Verify release and history | Eligible pending loan, repeat, invalid statuses, inspection, inconsistent laptop, unknown ID | Eligible cancellation sets closure time, releases laptop and keeps loan | Pending cancellation succeeded and history remained visible. Unsafe operations were rejected | Pass | Cancellation preserves the record and observes the existing lifecycle state | Guarded both writes |
| P4-C05 | Rollback and contention | Exercise failure and competing requests | Simulated insert and release failures, two allocation calls on separate SQLite connections | Failed writes roll back. At most one allocation persists | Both failure paths left the prior state intact. One competing request succeeded and the other was rejected | Pass | Conditional updates and SQLite write serialization protect the transition | Retained atomic writes and the unfinished-loan uniqueness constraint |
| P4-C06 | Authorisation | Verify scoped retrieval and protected methods | Staff, Student, missing/conflicting roles, anonymous requests, altered query string and absent CSRF token | Staff read all loans. Students read their own. Deny unauthorised operations and write GETs | Foreign loan detail returned 404 without protected content. POST restrictions, missing CSRF rejection and GET method checks passed | Pass | Dashboard visibility and endpoint permissions are independent | Applied owner filtering at query time and checked roles at endpoints and services |
| P4-C07 | Initial integration run | Identify wiring defects | First full run with Phase 4 changes | Suite runs without application errors | A missing `STAFF_ROLE` import caused a `NameError` when constructing the student selector | Fail, corrected | Student eligibility still needs both role constants | Restored the import. The next full run passed |
| P4-C08 | Final suite and schema | Confirm regressions and migration consistency | Complete suite, system check, dry-run migration generation, migration check and applied list | Full suite passes. No pending migrations or schema changes | 47 passed in 1.529 s, with zero system check issues. All commands exited 0. `loans.0001_initial` was applied | Pass | Phase 4 uses the existing domain schema and constraints | Saved the output and left development data untouched |

| P4-C09 | Duplicate registration integrity | Replay the reported sequence | Register the Example laptop, update its model to Training Laptop A, then submit HP EliteBook under the same asset tag via registration | Reject the duplicate and preserve the entire saved row | Django showed the duplicate tag error. The saved row, including its ID, serial number, description, status and timestamps, matched the snapshot. A fresh dashboard still showed Example Training Laptop A | Pass | The duplicate registration path did not reproduce the inventory discrepancy | Added a regression test in the isolated SQLite test suite |
| P4-C10 | Commit review retest | Confirm the added regression and migration consistency | Full suite, Django check and read-only migration checks | All tests pass, with no unapplied migration or model drift | 48 passed in 1.523 s, including the original 47 and the new regression. Zero system check issues, no pending migrations or model changes, and `loans.0001_initial` applied | Pass | The added regression required no production code or migration changes | Appended the actual results to the Codex transcript |

## Student-executed automated verification

The student transcript records 47 tests passing in 1.620 seconds, zero Django system check issues and a pass for the competing allocation requests test. This was the student's 11–12 December verification. The earlier independent Codex run passed 47 tests in 1.529 seconds. The 14 December Codex run includes the additional duplicate-registration regression. [Student transcript](P4-student-automated-results.txt) · [Codex transcript](P4-automated-results.txt)

## Student-executed browser verification · 11–12 December 2026

These are the student-reported observations from the disposable local database. [Browser procedure](manual-verification.md)

| Test ID | Area | Purpose | Input or condition | Expected result | Actual result | Pass or fail | What was learned | Action taken |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P4-S01 | Inventory | Register and edit a laptop | Staff opens the dashboard and uses the laptop form | Saved record and edited description are visible | Staff dashboard access and laptop update confirmation were verified. Exact initial registration and updated inventory values were incompletely captured | Partial | The update flow displayed a confirmation | Repeat with before-and-after values in Phase 6 |
| P4-S02 | Inventory | Reject duplicate tag | Register `P4-MANUAL-001` with HP EliteBook details | Duplicate validation error and one matching row | “Laptop with this Asset tag already exists.” Only one matching laptop was later visible. A later inventory screenshot displayed HP EliteBook | Pass for duplicate rejection | The observed validation and row count establish rejection. The later description remains unresolved | Replayed the sequence in an isolated test database under P4-C09 |
| P4-S03 | Allocation | Create a loan | Allocate `P4-MANUAL-001` to `p4_student` | Pending collection loan is visible | Loan 1 was allocated to `p4_student` for `P4-MANUAL-001`, due 18 December 2026 | Pass | Staff could allocate to the selected student | Recorded the loan ID, asset and date |
| P4-S04 | Lifecycle | Verify reservation | Check the asset after allocation | Reserved and absent from allocation choices | Laptop became **Reserved** and disappeared from the dropdown | Pass | Allocated equipment was excluded from new choices | Retained the status and selection observations |
| P4-S05 | Ownership | View own loan | Sign in as `p4_student` | Own loan is visible without Staff controls | Student retrieved their own loan. Staff-only controls were absent | Pass | The Student dashboard displayed the assigned loan | Recorded the observed access |
| P4-S06 | Allocation | Reject repeated request | Submit a stale allocation form from a second Staff tab | Duplicate allocation is rejected | Stale form submission was not attempted. The reserved asset's exclusion was observed under P4-S04 | Pending | Current dropdown filtering is verified. Stale submission is covered by the automated suite | Carry the browser replay into Phase 6 |
| P4-S07 | Authorisation | Check record ownership and Staff-only writes | `p4_student` opens another loan and attempts a cancellation POST | 404 for the foreign loan and 403 for cancellation | `/dashboard/loans/2/` returned 404. A CSRF-token-bearing POST to `/dashboard/loans/1/cancel/` returned 403. Only Loan 1 appeared on the Student dashboard | Pass | The expected read and write denials occurred in the browser | Recorded both statuses and the local debug behavior |
| P4-S08 | Cancellation | Cancel an eligible loan | Cancel Loan 1 as Staff | Cancelled status and confirmation | Staff received a success confirmation and Loan 1 became **Cancelled** | Pass | Staff completed the cancellation flow | Recorded the result |
| P4-S09 | Availability | Verify release | Check the laptop after cancelling Loan 1 | Available and selectable | `P4-MANUAL-001` returned to **Available**. Dropdown reappearance was not verified | Partial | Release was visible in inventory | Confirm selection in Phase 6 |
| P4-S10 | History | Verify cancellation keeps the loan | Open Loan 1 as Staff and Student after cancellation | The same cancelled loan is visible to both | Cancelled Loan 1 remained in Staff history. Student history was not rechecked | Partial | Staff could still retrieve the historical loan | Confirm Student history in Phase 6 |

Loan 2 remained assigned to `p4_other` with **Pending collection** status, and `P4-MANUAL-002` remained **Reserved**.

## Duplicate registration investigation

Registration and updating use distinct URL routes. The registration view passes no existing instance to `LaptopForm`, and a save is conditional on successful validation. The database unique asset-tag constraint backs up the form check. Updating requires an explicit laptop ID and writes the four editable fields and update timestamp. Allocation and cancellation services write lifecycle state and timestamps, while preserving laptop descriptions. [Routes](../../../src/loans/urls.py) · [Form](../../../src/loans/forms.py) · [Save view](../../../src/loans/views.py) · [Services](../../../src/loans/services.py)

P4-C09 used Django's isolated in-memory SQLite database and the HTTP test client. The test saved the intended description through the actual registration and update routes, submitted the duplicate, checked the original validation message and compared every stored field before and after. A fresh dashboard displayed **Example Training Laptop A**. The later **HP EliteBook** screenshot remains an unresolved student observation. The available evidence does not establish when or how the description was set. [Regression test](../../../src/loans/test_management.py)

## Checks carried into Phase 6

- P4-S01 and P4-S02 · Repeat registration and update in a fresh disposable database and retain the original, updated and post-rejection inventory values for `P4-MANUAL-001`.
- P4-S06 · Submit the stale form from the second Staff tab and verify that the request is rejected and the laptop still has one loan.
- P4-S09 · Check that the released laptop returns to the allocation dropdown.
- P4-S10 · Sign in as `p4_student` after cancellation and confirm Loan 1 remains visible in Student history.
- Confirm the foreign loan response uses a generic 404 with production-like debug settings. The disposable local settings used `DEBUG=True` and displayed Django's detailed 404 page during P4-S07. Production must set `DJANGO_DEBUG=false` so Django runs with `DEBUG=False`.

## Commit review · 14 December 2026

Allocation and cancellation use conditional database updates inside atomic transactions. The rollback tests verified that a failed loan insert leaves the laptop Available and a failed laptop release leaves the loan pending and the laptop Reserved. SQLite serializes writers. The competing-request test demonstrates one valid allocation on two test connections, and lock errors can require a manual retry. Sustained production contention and responsive layout have not been verified.

The Phase 3 direct ORM fixture with an Available laptop and a pending loan was kept out of the Phase 4 browser procedure. Allocation rejects a laptop with an unfinished loan, and cancellation requires a Reserved laptop.

Git exclusions were verified for local environment files, both virtual environments, SQLite databases and sidecars, and Python caches. The tracked example environment file remains available. Tracked and eligible untracked files contained no excluded artifacts or copy of the local Django key. The working tree remains based on `efae5e9`, with unstaged changes and untracked implementation and evidence files. The empty untracked `P4-student-automated-results.txt~` backup sits alongside the student transcript and should stay out of the commit.

Phase 4 is ready for commit review. The automated checks passed and the student results support the verified workflows. The unresolved description observation and remaining manual checks are recorded for Phase 6.

## Phase 6 verification cross-reference

Codex independently verified the edited record surviving the rejected duplicate, stale allocation rejection, restored dropdown entry, cancelled Student history, and the generic debug-off 404. The earlier student screenshot discrepancy remains unresolved. Remaining personal checks are pending for the consolidated session. [Independent testing](../phase-06/testing-record.md) · [Final student guide](../phase-06/final-student-verification.md)
