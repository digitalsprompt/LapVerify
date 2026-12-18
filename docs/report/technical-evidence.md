# LapVerify technical evidence for CET3016 Assessment 2

| Reference | Verified baseline |
| --- | --- |
| Final repository commit | `9c28bb6a7f00564508a2be5921310a5a8ee87cac` |
| Deployed application revision | `2683bf0faaf76b9eccad0a9539e422db0c4ac233`, observed by the student in Render |
| Hosted demonstration | [LapVerify](https://lapverify.onrender.com/) |
| Final verification | Student browser session on 15–16 December 2026. Independent regression and hosted verification on 16 December 2026. |

The Git diff from `2683bf0` to `9c28bb6` contains README, deployment, development log and testing evidence changes. The application, dependencies and deployment scripts are identical across the two commits. [Final verification record](../testing/final/final-testing-summary.md) · [Development log](../development-log.md)

## 1. Architecture and domain model

LapVerify is a server-rendered Django monolith with one operational dashboard. Django templates and bundled Bootstrap provide the UI, including the username greeting and role display. Views resolve the actor and dispatch forms, forms validate HTTP input, services enforce lifecycle rules, and the ORM and database enforce storage constraints. Django admin provides a separate read-only view of domain records for admitted Staff. The inspection comparison is computed from stored collection and return records each time it is needed. [Dashboard template](../../src/templates/dashboard.html) · [Views](../../src/loans/views.py) · [Forms](../../src/loans/forms.py) · [Services](../../src/loans/services.py) · [Design](../phase-03-design.md)

| Layer | Technology and role |
| --- | --- |
| Runtime and framework | Python **3.13.16** and Django **5.2.20** in the 5.2 LTS series. Django supplies URL routing, template rendering, auth, sessions, CSRF middleware, ORM, migrations and the test runner. |
| Presentation | Bootstrap **5.3.8** bundled locally, application CSS and server-rendered templates. Login and role-specific actions use the shared layout. |
| Local persistence | SQLite **3.50.4** in the verified environment. Django uses isolated in-memory or disposable file-backed databases for the recorded checks. |
| Hosted runtime and storage | Render Free HTTPS edge → Gunicorn **27.0.1** WSGI, one worker and two threads. WhiteNoise **6.12.0** serves collected static assets. Neon PostgreSQL holds persistent data, with `dj-database-url` and `psycopg` **3.3.10** configuring the TLS connection. The independent integration cluster ran PostgreSQL **17.10**, separate from the hosted database. |

[Python pin](../../.python-version) · [Dependency pins](../../requirements.txt) · [Bundled Bootstrap](../../src/static/vendor/bootstrap/bootstrap.min.css) · [Hosted settings](../../src/config/settings_render.py) · [Deployment guide](../deployment/render-deployment.md)

| Entity | Relationships and purpose | Main integrity rules |
| --- | --- | --- |
| `Laptop` | Inventory asset with tag, optional serial number, description, status and modification timestamp. One laptop can have many historical loans. | Unique nonempty asset tag, unique non-null serial number and a constrained status. |
| `Loan` | Links a laptop to a Student borrower and records the creator, expected return, lifecycle timestamps, Staff reviewer, outcome and review notes. | A partial unique constraint permits one unfinished loan per laptop. `Closed` and `Cancelled` loans remain available to history. Referenced users and laptops use Django `PROTECT`. |
| `Inspection` | Collection or return snapshot for a loan, with inspector, timestamp and notes. | One inspection of each type per loan. The loan and inspector references are protected. |
| `InspectionItem` | Condition and optional observation for one component of a snapshot. | Unique component per inspection, constrained component and condition choices, and protected inspection reference. The service requires all five tested components when completing a snapshot. |
| Django user and group | Django users represent borrowers, Staff, inspectors and reviewers. Group membership determines the LapVerify role. | Application access requires an active user with exactly one of `Student` or `Staff`. Django admin admission and domain permissions are checked separately. |

The five components are screen/display, keyboard/touchpad, body/hinges, charger/accessories and power/operation. The lifecycle couples loan and laptop states. Allocation creates `Pending collection` / `Reserved`. Collection moves them to `Active` / `On loan`. Return moves them to `Awaiting return review` / `Under review`. Final review closes the loan and sets the laptop to `Available` or `Maintenance`. Eligible cancellation leaves a `Cancelled` historical loan and releases the laptop. Clearance restores availability while retaining the original Maintenance review. [Models and database constraints](../../src/loans/models.py) · [Lifecycle services](../../src/loans/services.py)

## 2. Assessment requirements mapped to implementation

The criterion names below follow the repository's Phase 7 assessment review and final traceability matrix. The repository evidence provides project criteria and test results. Official rubric wording and mark allocations remain outside this evidence pack. [Assessment criteria review](../review/phase-07/quality-and-security-review.md#assessment-evidence-and-its-boundaries) · [Final traceability matrix](../testing/final/final-requirements-traceability.md)

| Assessment area | Implemented feature or assurance | Evidence to cite or demonstrate |
| --- | --- | --- |
| Related entities and persistent storage | Four related domain models, schema migration and constraints. SQLite locally and PostgreSQL on the hosted profile. | Phase 3 shell reopen and protected data checks. Phase 6 independent persistence. Both hosted loans survived the reported redeployment. [Phase 3 testing](../testing/phase-03/testing-record.md) · [Hosted observations](../testing/final/student-evidence-index.md) |
| Authentication and authorisation | Django sign-in and logout, exclusive application roles, owner-scoped Student loans, Staff-only lifecycle decisions and read-only domain admin. | Separate actors, invalid sign-in, role denial and logout, scoped read/write, CSRF and admin tests. Hosted Staff and Student dashboards and admin observations. [Security tests](../../src/loans/test_security.py) · [Student evidence](../testing/final/student-evidence-index.md) |
| Meaningful operations and business rules | Staff inventory registration and edits, allocation and cancellation, Student collection, Staff return and review, condition comparison and clearance. | Demonstrate the two recorded inspection outcomes, then compare the availability change with the preserved loan review. [Lifecycle tests](../../src/loans/test_inspections.py) · [Hosted loans](../testing/final/student-evidence-index.md) |
| Validation and reliability | Input checks, guarded transitions, atomic writes, uniqueness, error handling and preservation of inspection history. | Duplicate registration, rollback and competing-request checks. Rejected stale allocation and maintenance confirmation. [Management tests](../../src/loans/test_management.py) · [Phase 6 independent evidence](../testing/phase-06/testing-record.md#codex-executed-integration-and-browser-verification) |
| Testing and verification | Unit and service tests, Django HTTP integration, headless Chrome, local benchmarks, hosted public smoke and student browser testing. | Cross-reference expected and observed outcomes and name the executor. [Final testing summary](../testing/final/final-testing-summary.md) · [Student evidence index](../testing/final/student-evidence-index.md) |
| Technical evaluation and reflection | Code excerpts and design alternatives, measured query behaviour and response growth, defect reproductions and traceable fixes. | Explain the guarded update, component comparison and freshness test. Compare local performance and remaining deployment or audit risks. [Critical review](../review/phase-07/critical-code-review.md) · [Performance data](../testing/phase-06/P6-performance-results.txt) |
| Deployment evidence | Pinned build, migrations, role provisioning, collected static assets, TLS database connection, live public verification and student-confirmed persistence. | Walk from deployment scripts to the public transcript and the post-redeployment status of both assets and loans. [Deployment guide](../deployment/render-deployment.md) · [Hosted profile transcript](../testing/final/final-hosted-profile-results.txt) · [Public smoke](../testing/final/final-public-smoke-results.txt) |

## 3. Automated, integration and student testing

### Automated suite results

The acceptance expectation for each run was a passing suite with zero ordinary Django system-check issues. The transcripts record the following actual outcomes. The final SQLite and isolated PostgreSQL runs executed the same 71 test IDs. PostgreSQL used Django's application test settings with a TLS database connection to the disposable loopback cluster. Hosted settings were exercised in the separate Gunicorn integration run. [Environment and test-ID audit](../testing/final/final-local-checks.txt) · [Hosted profile transcript](../testing/final/final-hosted-profile-results.txt)

| Executor and run | Actual result | Preserved transcript |
| --- | --- | --- |
| Student · Phase 3 initial suite | **31/31** in **1.249 s**. | [Initial student suite](../testing/phase-03/P3-student-automated-results.txt) |
| Student · Phase 3 after logout correction | **33/33** in **1.234 s**, including the 403 regressions. | [Student correction retest](../testing/phase-03/P3-student-403-retest.txt) |
| Student · Phase 4 | **47/47** in **1.620 s**, including competing allocation. Codex subsequently added the duplicate registration regression. | [Student Phase 4 suite](../testing/phase-04/P4-student-automated-results.txt) |
| Student · Phase 5 | **63/63** in **2.038 s**, including competing allocation and collection. | [Student Phase 5 suite](../testing/phase-05/P5-student-automated-results.txt) |
| Codex · final SQLite | **71/71** in **4.662 s**, zero ordinary system-check issues. Django created and destroyed its in-memory test database. | [Final SQLite transcript](../testing/final/final-sqlite-results.txt) |
| Codex · final isolated PostgreSQL | **71/71** in **5.302 s**, zero ordinary system-check issues. Django created and destroyed its test database in the temporary cluster. | [Final PostgreSQL transcript](../testing/final/final-postgresql-results.txt) |

The final suite checks model constraints, identity and authorisation, inventory registration and editing, allocation and cancellation, collection and return, comparison, review and clearance, configured hosts and TLS requirements, and competing requests. A failed insert or rejected transition is checked against persisted state. Suite durations describe regression execution and do not measure application response time. [Final requirements traceability](../testing/final/final-requirements-traceability.md)

### Independent integration · Codex

| Case | Expected outcome | Actual outcome |
| --- | --- | --- |
| P6-I01 · Auth and role denial | Anonymous users redirect. Users with either denied role receive the safe denial page and can end the session using a valid CSRF POST. Dashboard and admin rights follow the role policy. | Invalid sign-in left no session. Both denied roles received 403 and could log out. Logout GET returned 405 and tokenless POST returned 403. Admin checks and the Student warning matched the policy. |
| P6-I02 · Inventory, allocation and cancelled history | Duplicate POST preserves the edited laptop. Stale allocation and an earlier return date are rejected. Cancellation restores selection and preserves owner history. A foreign loan returns a generic 404. | The edited row was unchanged after duplicate rejection. Today was accepted, yesterday was refused, the stale request left one loan, and cancellation restored the selector and owner history. The distinct other-Student session received a generic 404. |
| P6-I03 and I05 · Validation and browser paths | Forged or incomplete input, foreign writes, repeats, disallowed methods and missing CSRF cause safe rejection. All four admin models deny ordinary writes. | CSRF-enforced Django requests and headless Chrome exercised rendered forms and distinct sessions. Rejections left the domain snapshot unchanged. The browser confirmed read-only domain admin and both successful lifecycle flows. |
| P6-I04 · Comparisons and Staff review | Unchanged comparison gives 0/5. Two condition differences give 2/3, with wording flagged separately. Blank review notes fail in that case. Clearance restores availability while preserving inspections and the review. | Both counts matched. Observation wording was flagged, blank review notes were rejected, valid review closed both loans, and clearance preserved the Maintenance outcome and inspection data. |
| P6-I06 · Atomicity and integrity | A forced final-write error rolls back all related writes. Duplicate records and incomplete comparisons are refused. Competing requests leave one valid outcome and data survives process restart. | Forced failures rolled back collection, return and review. Unique constraints rejected duplicates, an incomplete return blocked comparison and review, and competing returns and reviews each produced one success. A second process reopened the fixture database and verified history. |

[Independent testing record](../testing/phase-06/testing-record.md#codex-executed-integration-and-browser-verification) · [HTTP and headless Chrome transcript](../testing/phase-06/P6-integration-results.txt)

### Student manual and hosted observations

The student used disposable SQLite for the Phase 3 database checks and reported hosted browser observations for 15–16 December 2026. The identifiers in this table point to the student evidence index. [Phase 3 database evidence](../testing/phase-03/testing-record.md) · [Final student evidence index](../testing/final/student-evidence-index.md)

| Check | Expected outcome | Student-observed outcome |
| --- | --- | --- |
| P3-DB01–DB08 · Database | Create and retrieve a laptop and linked loan, reject duplicates and deletion of referenced records, and retain data after reopening the shell. | **8/8 passed** on 10 December. Duplicate asset tag, unfinished loan, collection inspection and duplicate component raised `IntegrityError`. Four protected deletions raised `ProtectedError`. Reopening the shell recovered the linked historical records with their original IDs and values. |
| F-S01 and F-S02 · Accounts and inventory | Staff and Student sign in and see their own role-specific pages. Staff register a laptop and allocate it to an eligible Student. | Both roles signed in and saw the corresponding dashboards. Staff registered and allocated the demonstration laptops, and the student observed lifecycle transitions. |
| F-S03 · Loan 1, `LV-001`, Dell Latitude 5420 | Five Good conditions at both inspections give 0 changed and 5 unchanged. An explicit Available decision closes the loan and releases the laptop. | **0 changed, 5 unchanged.** Staff selected **Available**, and Loan 1 was **Closed**. |
| F-S04 and F-S05 · Loan 2, `LV-002`, HP EliteBook 840 | Two changed conditions give 2 changed and 3 unchanged. Maintenance review closes the loan, and clearance returns the laptop to Available while retaining the decision. | Body/hinges changed **Minor damage → Major damage** and charger/accessories changed **Minor damage → Missing**. The other three remained Good. **2 changed, 3 unchanged.** Staff selected **Maintenance** and recorded “Inspect body damage and replace missing charger before reissue.” Loan 2 was **Closed**. Clearance restored availability and the original review remained. |
| F-S06 and F-S07 · Admin and safe errors | Student is restricted from Django admin. Admitted Staff can view the read-only loan listing. Denied and missing pages reveal no debug data. | Student restriction and the Staff read-only loan listing were observed. **Not Found** and **Access Denied** appeared without debugging details. The student report describes the pages without providing HTTP status codes for these observations. |
| F-S08 · Redeployment | Application restart keeps loan status, laptop status, comparisons and historical decisions. | The student observed deployment `2683bf0` and successful redeployment on 16 December. Afterwards both laptops remained **Available**, both loans **Closed**, and comparison counts and original review outcomes were preserved. |

## 4. Significant defects and retests

| Finding | Diagnosis and corrective action | Verified result |
| --- | --- | --- |
| Phase 2 · Homepage elements missing | Student found missing navigation, description and slogan. Shared and home templates gained those elements. | Three automated checks failed before the correction and the seven-test suite passed afterwards. The student then confirmed the elements in the browser. [Development log](../development-log.md#phase-2-manual-testing-follow-up) · [Phase 2 record](../testing/phase-02/testing-record.md) |
| Phase 3 · HTTP 403 left authenticated users without a visible logout | Used the shared base for a safe Access Denied page with a public home link and CSRF-protected POST logout. The response kept HTTP 403. | Independent retest **33/33 in 1.263 s**. Student repeated **33/33 in 1.234 s** and confirmed logout returned to the public homepage. [Codex retest](../testing/phase-03/P3-403-retest-results.txt) · [Student retest](../testing/phase-03/P3-student-403-retest.txt) |
| Phase 4 · Missing `STAFF_ROLE` import | The Student selector referenced an undefined constant. Restoring the import allowed the selector to exclude conflicting-role accounts. | Follow-up **47/47 in 1.529 s**. With the later duplicate regression, **48/48 in 1.523 s**. [Phase 4 transcript](../testing/phase-04/P4-automated-results.txt) |
| Phase 4 · Duplicate registration screenshot discrepancy | A later screenshot displayed HP EliteBook. Independent replay of registration, an edit and a rejected duplicate compared every stored field. The original edited record remained intact. A regression now covers that sequence. | The row-preservation regression passed independently in Phase 4, was corroborated in Phase 6 and passed on both final engines. The screenshot remains an unresolved observation. [Investigation](../testing/phase-04/testing-record.md#duplicate-registration-investigation) · [Regression source](../../src/loans/test_management.py#L94) |
| Phase 5 · False checkbox value cleared maintenance | The checkbox widget treated `confirmed=no` as selected. The form now requires the raw checked value `on`, and the service requires `True`. | The focused negative case reproduced the release before correction and passed after correction. Final independent Phase 5 run **65/65 in 1.872 s**. [Phase 5 regression transcript](../testing/phase-05/P5-automated-results.txt) |
| Phase 6 · A stale clearance form released a later Maintenance decision | The status could be the same in two maintenance cycles. The update now also matches the displayed laptop modification timestamp. | Two-cycle regression demonstrated rejection of the old form and acceptance of a fresh confirmation. **18** focused tests passed, followed by **66/66 in 1.936 s**. [Phase 6 transcript](../testing/phase-06/P6-automated-results.txt) |
| Phase 7 · Four protected HTML responses lacked cache controls | Applied Django's `never_cache` to the common dashboard renderer, including form validation errors. | The four checks failed before correction and passed afterwards. Full retest **67/67 in 1.965 s**. Final isolated HTTP smoke confirmed `private` and `no-store`. [Phase 7 transcript](../review/phase-07/P7-automated-results.txt) · [Hosted-profile transcript](../testing/final/final-hosted-profile-results.txt) |
| Render · Initial secret-key validation failure reported by the student | Hosted startup requires a private strong `DJANGO_SECRET_KEY`. The exact rejected key and failed criterion are unrecorded. Supplying a compliant strong key is the configuration remedy. | Student reported successful redeployment. Independent hosted-profile startup and missing or unsafe settings regressions passed. [Development log](../development-log.md#16-december-2026--final-application-verification-and-evidence-consolidation) · [Configuration regressions](../../src/config/test_render_settings.py) |

## 5. Exact source excerpts and critical analysis

The excerpts are verbatim from the traditional-comment revision. Use the current ranges when citing the reviewed source. The original ranges identify the corresponding functions at `9c28bb6` and deployed revision `2683bf0`. See the [line reference table](#source-line-references-for-the-report). [Prior critical review](../review/phase-07/critical-code-review.md)

### A. Transactional loan allocation

`src/loans/services.py`, lines **90–120**. [Allocation source](../../src/loans/services.py#L90)

```python
def allocate_loan(*, actor, laptop_id, student_id, expected_return_date):
    if not is_lapverify_staff(actor):
        raise PermissionDenied
    if expected_return_date is None or expected_return_date < timezone.localdate():
        raise LoanOperationError('Enter an expected return date of today or later.')

    try:
        # Reserve the laptop and create the loan in one transaction.
        with transaction.atomic():
            # Claim the asset before inserting the loan. A competing request
            # must still match availability, and a failed insert rolls back
            # the reservation.
            claimed = available_laptops().filter(pk=laptop_id).update(
                status=LaptopStatus.RESERVED, updated_at=timezone.now(),
            )
            if not claimed:
                raise LoanOperationError('Select an available laptop without an unfinished loan.')

            student = eligible_students().filter(pk=student_id).first()
            if student is None:
                raise LoanOperationError('Select an active user with the Student role only.')

            return Loan.objects.create(
                laptop_id=laptop_id, student=student, created_by=actor,
                expected_return_date=expected_return_date,
                status=LoanStatus.PENDING_COLLECTION,
            )
    except IntegrityError as error:
        raise LoanOperationError('The allocation conflicts with existing records. Refresh and try again.') from error
    except OperationalError as error:
        raise LoanOperationError('The database could not complete the allocation. Try again.') from error
```

The first write claims the laptop using its expected availability and the absence of an unfinished loan. A zero-row update aborts the operation, and Student eligibility and loan creation must complete within the same transaction. Failure rolls back the earlier reservation. The partial unique constraint backs up the service rule if another write path attempts to create a conflicting loan. The failed-insert and concurrent-claim regressions are suitable evidence to pair with this excerpt. [Availability predicate](../../src/loans/services.py#L34) · [Unique constraint](../../src/loans/models.py#L106) · [Rollback regression](../../src/loans/test_management.py#L190) · [Concurrency regression](../../src/loans/test_management.py#L301)

**Trade-off.** Conditional updates and a database constraint work on both verified backends. SQLite serializes writers, so unrelated writes can contend, and the generic `OperationalError` response groups transient locks with other database failures. PostgreSQL row locking with `select_for_update()` could support independent writes to different rows and a re-read under lock. It would require consistent lock ordering and explicit deadlock, timeout and retry policy. The existing tests establish the sampled outcomes. The sustained contention profile still needs measurement. [Allocation review](../review/phase-07/critical-code-review.md#a--transactional-loan-allocation)

### B. Deterministic condition comparison

`src/loans/inspections.py`, lines **85–93**. [Comparison source](../../src/loans/inspections.py#L85)

```python
def compare_conditions(loan, collection, returned):
    before = saved_items(loan, collection, InspectionType.COLLECTION)
    after = saved_items(loan, returned, InspectionType.RETURN)
    if returned.inspected_at < collection.inspected_at:
        raise InspectionDataError('The inspection dates are out of order.')
    return ConditionComparison(tuple(
        ComponentComparison(label, before[component], after[component])
        for component, label in InspectionComponent.choices
    ))
```

`saved_items()` verifies the snapshot type, loan ownership of the snapshot and the collection inspector, then validates a full indexed checklist. Comparison follows the five defined component choices, so insertion order cannot change the matching or display order. The result counts changes in condition labels. Observation strings have their own flag. Invalid snapshots cause the view to mark comparison unavailable. [Snapshot and checklist validation](../../src/loans/inspections.py#L26) · [Comparison counts and flags](../../src/loans/inspections.py#L53) · [Comparison tests](../../src/loans/test_inspections.py#L228)

**Trade-off.** Deriving the result from preserved snapshots avoids synchronising a comparison table and keeps the input history visible. String inequality can flag punctuation or wording changes, and condition labels cannot establish causation or liability. Staff make and document the final decision. A versioned, materialised result would be relevant if bulk reporting or historical algorithm-version retention became a requirement, with additional storage, recomputation and consistency work. [Comparison review](../review/phase-07/critical-code-review.md#b--deterministic-condition-comparison)

### C. Version-aware maintenance clearance

`src/loans/services.py`, lines **275–290**. [Clearance source](../../src/loans/services.py#L275)

```python
def clear_maintenance(*, actor, laptop_id, confirmed, expected_updated_at):
    if not is_lapverify_staff(actor):
        raise PermissionDenied
    if confirmed is not True:
        raise LoanOperationError('Confirm that the laptop is suitable for reuse.')

    try:
        # Match eligibility and freshness in one write, including after a
        # later maintenance decision returns the laptop to the same status.
        cleared = maintenance_laptops().filter(pk=laptop_id, updated_at=expected_updated_at).update(
            status=LaptopStatus.AVAILABLE, updated_at=timezone.now(),
        )
        if not cleared:
            raise LoanOperationError('The laptop has changed or is ineligible for clearance. Refresh the laptop details and confirm again.')
    except (IntegrityError, OperationalError) as error:
        raise LoanOperationError('The database could not clear maintenance. Refresh and try again.') from error
```

Staff confirmation is checked by the form and service. The eligible-laptop query requires Maintenance and the absence of unfinished loans. The conditional write also matches the timestamp the view placed in the form. That match rejects an old submission after a later maintenance decision even if the displayed status would look identical. The update affects the laptop's current availability and timestamp. The historical outcome remains on the loan. [Eligibility predicate](../../src/loans/services.py#L82) · [Form timestamp](../../src/loans/views.py#L111) · [Form confirmation](../../src/loans/forms.py#L107) · [Stale replay regression](../../src/loans/test_inspections.py#L395)

**Trade-off.** A generic modification timestamp avoids a schema change and also makes the form stale after a description edit. Confirmation and freshness do not prove the physical assessment happened. A dedicated decision version and recorded clearance event would distinguish maintenance cycles and capture an actor, time and reason. That design adds schema, permissions and retention work. Holding a database lock during the human review would increase contention, and locking only during the POST still leaves the stale-form interval to address. [Clearance review](../review/phase-07/critical-code-review.md#d--confirmation-and-stale-maintenance-clearance)

### Cross-cutting design choices

The monolith lets the application update related records within one database transaction and use Django's session and CSRF controls end to end. An API and separate frontend would allow independent client deployment at the cost of new contracts, serialisation and permission surfaces. Shared rendering and eager loading reduce duplication and the measured SQL count, while the Staff page still renders every inventory and loan row. The service and model constraint both enumerate unfinished states, so changes to those states must be reviewed together. [Maintainability review](../review/phase-07/critical-code-review.md#e--maintainability-and-performance)

## 6. Authentication, authorisation, validation and data integrity

| Boundary | Actual implementation | Relevant evidence or limitation |
| --- | --- | --- |
| Authentication and session | Django login, password hashing and session middleware. The login view uses the dashboard as the signed-in destination. The dashboard requires authentication. Logout uses POST with CSRF protection, including from the 403 page. | Requests with invalid credentials, unsafe redirect targets, missing CSRF, logout GET and successful logout are tested. [Views](../../src/loans/views.py#L34) · [Base template](../../src/templates/base.html) · [Django settings](../../src/config/settings.py) · [Security tests](../../src/loans/test_security.py) |
| Role and object checks | The role helper rejects inactive, missing-role and conflicting-role users. Loan lookup filters Student records by the current user before searching by ID. State-changing views and services verify the actor, and service calls derive actor and lifecycle state on the server. | Separately authenticated sessions test foreign reads and collection attempts. Generic foreign-record responses avoid exposing another borrower's data. [Role policy](../../src/loans/permissions.py) · [Loan lookup](../../src/loans/views.py#L48) · [Collection service](../../src/loans/services.py#L176) |
| HTTP methods and administrative access | Protected writes use POST with Django's CSRF middleware. Domain admin requires active Django staff admission, the Staff application role and `view` access. `LapVerifyReadOnlyAdmin` denies add, change and delete. `configure_roles` grants the Staff group's domain view permissions. | Phase 6 exercised direct write denials independently. Staff dashboard membership alone does not grant Django admin admission. [Routes](../../src/loans/urls.py) · [Admin](../../src/loans/admin.py#L13) · [Role setup](../../src/loans/management/commands/configure_roles.py) |
| Server-side input validation | Model and form validation enforce inventory fields, required selections and date bounds. Lifecycle forms reject unexpected fields, duplicate keys and uploads. A completed checklist requires one tested condition per component. Review notes must contain a letter or digit if any condition changed or the outcome is Maintenance. | `NOT_TESTED` is a stored choice but the completion validator excludes it. Text fields accept free text, with service-level trimming and rejection of null characters. This leaves data minimisation and meaningful phrasing to Staff policy. [Lifecycle forms](../../src/loans/forms.py#L51) · [Checklist validation](../../src/loans/inspections.py#L8) · [Review service](../../src/loans/services.py#L237) |
| Storage and lifecycle invariants | The schema enforces keys, choice constraints and partial uniqueness. Django `PROTECT` helps preserve referenced history. Atomic services coordinate cross-model state, timestamps, actor permissions and complete inspections. | Phase 3's direct ORM fixture persisted an Available laptop with a Pending collection loan, illustrating the boundary between schema rules and the later service transition. Completed inspections are preserved through the ordinary interface and domain admin. Privileged database changes remain possible. [Models](../../src/loans/models.py) · [Phase 3 record](../testing/phase-03/testing-record.md) · [Services](../../src/loans/services.py) |
| Protected responses and deployment controls | Hosted settings force debug off, restrict the hostname and trusted origin, trust Render's HTTPS proxy, enable Secure cookies and redirect HTTP. Shared dashboard rendering sets `private` and `no-store`. | The isolated hosted-profile smoke verified secure login and dashboard headers. The public smoke verified HTTPS redirection, login CSRF and a generic missing page. Hosted cache directives apply to compliant HTTP caches. [Hosted settings](../../src/config/settings_render.py#L50) · [Dashboard renderer](../../src/loans/views.py#L90) · [Hosted profile transcript](../testing/final/final-hosted-profile-results.txt) · [Public transcript](../testing/final/final-public-smoke-results.txt) |

## 7. Actual performance measurements

The Phase 6 benchmark ran on macOS arm64 using Python 3.13.16, Django 5.2.20 and disposable file-backed SQLite 3.50.4 with `DEBUG=False` and DELETE journal mode. It measured synchronous Django test-client reads including middleware, SQL and template rendering. Each HTTP route had three warmups and 25 timed samples, and the prefetched comparison had 100 timed samples after warmup. The recorded p95 is the nearest-rank sample. SQL counts came from a separate untimed instrumentation pass. The transcript preserves the reproduction script and records the discarded zero-SQL instrumentation attempt. [Method and raw output](../testing/phase-06/P6-performance-results.txt)

| Operation | 30 laptops, 138 loans, 15 students | 150 laptops, 690 loans, 75 students | SQL statements on each fixture |
| --- | --- | --- | --- |
| Staff dashboard | **12.820 ms** median, **15.359 ms** p95, **96,784 B** | **47.085 ms** median, **51.479 ms** p95, **463,001 B** | 7 |
| Student dashboard | **2.393 ms** median, **2.785 ms** p95, **10,966 B** | **6.840 ms** median, **7.465 ms** p95, **46,734 B** | 4 |
| Student loan and rendered comparison | **4.138 ms** median, **5.217 ms** p95, **18,502 B** | **8.772 ms** median, **10.493 ms** p95, **54,270 B** | 8 |
| Staff loan and rendered comparison | **14.630 ms** median, **17.805 ms** p95, **104,404 B** | **49.828 ms** median, **75.563 ms** p95, **470,621 B** | 12 |
| Prefetched five-component comparison | **0.024 ms** median, **0.025 ms** p95 | **0.024 ms** median, **0.026 ms** p95 | 0 after prefetch |

`select_related`, inspection prefetching and the Staff cancellation `Exists` annotation explain the fixed statement counts in these cases. Staff dashboard HTML grew about **4.8×** and median runtime about **3.7×** for the larger fixture. That is evidence of rising per-query and rendering work despite stable statement counts. The selected Student's loan list grew from 23 to 115 loans. [Dashboard data loading](../../src/loans/views.py#L91) · [Raw measurements](../testing/phase-06/P6-performance-results.txt)

Across **36 controlled two-connection rounds**, every pair produced one success and one guarded rejection with consistent persisted state. The 12-round medians were **3.423 ms** for allocation, **3.779 ms** for collection and **4.055 ms** for collection versus cancellation. The corresponding p95 values were **4.774**, **4.306** and **4.311 ms**. Round times include thread scheduling and cleanup. The benchmark predates the final interface revision and covers local in-process behaviour. Network, browser painting, cold starts, hosted PostgreSQL latency, larger populations and sustained concurrency remain unmeasured. [Concurrency results and method](../testing/phase-06/P6-performance-results.txt)

## 8. Hosted deployment and persistence

The build installs pinned dependencies and collects static assets. Startup runs `migrate --noinput`, then `configure_roles`, then Gunicorn. The hosted profile reads required secrets from the process environment and connects to Neon PostgreSQL over TLS. Render's local filesystem is ephemeral, so persistent application data live in PostgreSQL. The two deployment warnings **W005** and **W021** reflect the observed one-hour, hostname-only HSTS policy, with subdomains and preload left off. [Build script](../../scripts/render-build.sh) · [Start script](../../scripts/render-start.sh) · [Hosted settings](../../src/config/settings_render.py) · [Deployment guide](../deployment/render-deployment.md)

| Check and executor | Expected outcome | Actual outcome |
| --- | --- | --- |
| Codex · dependencies, migrations and static build | Runtime pins resolve, schema matches migrations, and static files collect into a fresh manifest. | Eight direct pins and the matching `psycopg-binary` verified. `pip check` passed. Both disposable engines applied `loans.0001_initial` with no pending migrations or model drift. Fresh static collection copied **130** files and produced hashed app, Bootstrap and admin CSS. [Local checks](../testing/final/final-local-checks.txt) · [Hosted profile](../testing/final/final-hosted-profile-results.txt) |
| Codex · hosted profile on loopback | Hosted startup serves HTTPS-aware requests, rejects an invalid host, applies secure cookie and cache policy, and preserves database state on repeated startup. | Gunicorn and WhiteNoise served the site with TLS **1.3** PostgreSQL under **Read Committed** isolation. The isolated authenticated smoke exercised login, logout, CSRF, a protected loan, cache headers and generic errors. Repeated startup retained the fixture loan, user and role memberships and reported no migrations to apply. [Hosted profile](../testing/final/final-hosted-profile-results.txt) |
| Codex · public Render GETs | Live homepage and styles load, HTTP upgrades to HTTPS, unauthenticated dashboard redirects to login, and missing route responds generically. | HTTPS homepage and login both **200**, CSS both **200** and byte-for-byte identical to the built files, HTTP redirect **301**, anonymous dashboard **302**, and generic missing route **404**. The login CSRF field, Secure CSRF cookie and HSTS were observed. [Public smoke](../testing/final/final-public-smoke-results.txt) |
| Student · hosted records following redeployment | Both laptops and loans retain correct status, with comparison and historical review still accessible. | **LV-001 and LV-002 Available**, **Loans 1 and 2 Closed**, counts **0/5** and **2/3** preserved, and Loan 2's original **Maintenance** decision remained. [Student redeployment observation](../testing/final/student-evidence-index.md) |

The isolated startup and database regression tests used disposable databases. Independent live verification used unauthenticated GETs. Code identity is established through Git and the matching public assets, with the deployed SHA taken from the student's Render observation. Recovery from deletion, restoration from backup and production load fall outside the persistence evidence. The local audit verified exclusions for dotenv files, virtual environments, SQLite and sidecars, Python caches and generated static output, and scoped scans for credential and session artefacts. [Repository audit](../testing/final/final-local-checks.txt) · [Final verification](../testing/final/final-testing-summary.md)

## 9. Prioritised recommendations

| Priority and trigger | Recommendation and technical reason | Acceptance evidence |
| --- | --- | --- |
| **1 · Assessment evidence close-out** | If further personal coverage is needed, use separate fictional browser profiles and document the exact roles, checks and outcomes. Capture blank-note rejection, observation-only changes, other-Student collection denial and admin boundaries. This resolves attribution gaps while preserving access rules and history. | Attach real, sanitised evidence references to the matching test IDs. Keep the original Phase 4 screenshot discrepancy open unless a controlled replay establishes its cause. |
| **2 · Before unusual load or real university data** | Establish role-grant review, login abuse controls, redacted failure monitoring, free-text and retention rules, and database backup and restore procedures. Prefer a service plan that fits demonstrated reliability and recovery requirements if free-tier sleeping or quotas become incompatible. | Run admission and revocation checks, test a restore on a disposable branch, review logs for redaction and confirm operator access follows least privilege. |
| **3 · As the Staff dataset grows** | Paginate Staff inventory and loans, keeping eligibility filters and owner scoping on the server. Lead with this change because measured HTML and rendering time grew even with stable SQL counts. | Re-run the same small and large fixtures and compare response bytes, median, p95 and SQL counts. Verify form errors and filter persistence while navigating pages. |
| **4 · When write contention matters** | Benchmark the existing conditional-update transactions on disposable PostgreSQL under a sustained mixed workload. Compare row locks and bounded retries only after measuring lock waits and conflicts. | Measure throughput, p95, lock failures and retries alongside persisted invariants. Exercise deadlock, timeout and rollback behaviour before changing the transaction strategy. |
| **5 · When maintenance accountability is required** | Add a decision-specific version and append-only clearance event with actor, time and reason. This separates description edits from maintenance decisions and creates durable clearance history. | Test replay across successive decisions, successful current clearance and preservation of original inspections and review outcome. |

[Phase 7 prioritised limitations](../review/phase-07/limitations-and-recommendations.md) · [Phase 6 measurements](../testing/phase-06/P6-performance-results.txt) · [Deployment limitations](../deployment/render-deployment.md#free-tier-limits-troubleshooting-and-rollback)

## 10. AI-assisted development and verification

| Documented assistance | How the output was checked |
| --- | --- |
| Codex assisted with repository inspection, design and implementation of models, security and lifecycle services, and test design. | The development log records baseline discovery counts, migration checks and full-suite reruns. The missing `STAFF_ROLE` import surfaced in the first Phase 4 integration run and was corrected before the subsequent passing suite. [Development log](../development-log.md#11-december-2026--phase-4--laptop-and-loan-management) · [Phase 4 automated transcript](../testing/phase-04/P4-automated-results.txt) |
| Codex assisted with defect diagnosis, targeted regression design and independent browser and HTTP verification. | Before-and-after tests established the false checkbox, stale clearance and protected cache defects. Phase 6 exercised independent sessions and forced-write rollback on disposable fixtures. Invalid timing instrumentation was identified and replaced by a separate SQL counting pass. [Independent Phase 6 record](../testing/phase-06/testing-record.md) · [Phase 7 review](../review/phase-07/quality-and-security-review.md) · [Benchmark method](../testing/phase-06/P6-performance-results.txt) |
| Codex assisted with hosted configuration, build and security checks, and evidence consolidation. | The same 71 tests passed on both engines. Hosted-profile startup and configuration failures were tested separately. Public assets were compared with the local build, migration checks ran on disposable databases, and Git exclusions were audited. [Final verification and evidence](../testing/final/final-testing-summary.md) |
| The student executed earlier suites and performed hands-on domain and hosted browser checks. | Student transcripts record personally run test counts. The hosted index attributes real observations to the student, including both condition workflows and records after redeployment. These checks provide evidence from a separate executor and environment. [Student evidence index](../testing/final/student-evidence-index.md) |

Codex prepared this evidence pack from the recorded transcripts and the pinned source. Every excerpt was checked against the repository commit. The development log records activities and verification outcomes and supplies the attribution evidence available for the evaluation. [Development log](../development-log.md)

## 11. Outstanding checks and evidence limits

- **Personal coverage.** The student report leaves account-specific no-role and conflicting-role logout flows, the full logout request sequence, some admin details and write routes, and protected cache headers without final personal evidence. It also leaves stale allocation replay, restored selection after cancellation, cancelled Student history, a distinct other-Student collection attempt, premature and repeated inspection or review paths, blank review notes and observation-only flags open personally. Automated or earlier independent integration checks cover these scenarios. [Outstanding student checks](../testing/final/student-evidence-index.md#student-checks-still-open-or-only-partly-evidenced) · [Phase 6 integration](../testing/phase-06/testing-record.md#codex-executed-integration-and-browser-verification)
- **Student evidence metadata.** The hosted notes identify the two demonstration assets and loan IDs. Screenshot filenames, exact hosted account identities and browser network status codes were not supplied. The original Phase 4 description discrepancy remains unresolved. The initial Render key failure is documented as reported, with the exact failing validation criterion unrecorded. [Student evidence index](../testing/final/student-evidence-index.md) · [Defect register](../testing/final/final-testing-summary.md#defects-corrections-and-retests)
- **Operational assurance.** The free assessment deployment can cold-start and is subject to hosting and database quotas. The local timings precede the final interface, Staff lists are unpaginated, and production load and recovery testing remain open. SQLite's serialized writes constrain its local concurrency. [Performance transcript](../testing/phase-06/P6-performance-results.txt) · [Deployment limits](../deployment/render-deployment.md#free-tier-limits-troubleshooting-and-rollback)
- **Scope and accountability.** The prototype uses fictional accounts and devices, with no real university identity, asset or student-record integration. Clearance lacks a dedicated audit event. Form confirmation and reported conditions depend on human observations. Read-only admin preserves history through the ordinary interface, while privileged access and real-data governance remain separate operational concerns. [Design and limitations](../review/phase-07/limitations-and-recommendations.md)

## Source line references for the report

These ranges identify the source after the traditional-comment revision. Use the original ranges for citations pinned to `9c28bb6` or `2683bf0`. Use the current ranges for citations to the commented submission source.

| Excerpt or supporting reference | Original lines | Commented lines |
| --- | --- | --- |
| Transactional allocation service | `src/loans/services.py` 82–109 | [90–120](../../src/loans/services.py#L90) |
| Guarded allocation write in the critical review | `src/loans/services.py` 89–95 | [98–106](../../src/loans/services.py#L98) |
| Condition comparison | `src/loans/inspections.py` 75–83 | [85–93](../../src/loans/inspections.py#L85) |
| Version-aware maintenance clearance service | `src/loans/services.py` 252–265 | [275–290](../../src/loans/services.py#L275) |
| Conditional clearance in the critical review | `src/loans/services.py` 258–263 | [281–288](../../src/loans/services.py#L281) |
| Loan ownership lookup | `src/loans/views.py` 42–49 | [48–55](../../src/loans/views.py#L48) |
| Dashboard data retrieval in the critical review | `src/loans/views.py` 86–95 | [95–104](../../src/loans/views.py#L95) |
| Protected dashboard cache decorator | `src/loans/views.py` 81 | [90](../../src/loans/views.py#L90) |
| Allocation rollback regression | `src/loans/test_management.py` 186 | [190](../../src/loans/test_management.py#L190) |
| Competing allocation regression | `src/loans/test_management.py` 294 | [301](../../src/loans/test_management.py#L301) |
| Comparison ordering and observation regression | `src/loans/test_inspections.py` 223 | [228](../../src/loans/test_inspections.py#L228) |
| Invalid clearance confirmation regression | `src/loans/test_inspections.py` 370 | [377](../../src/loans/test_inspections.py#L377) |
| Stale maintenance clearance regression | `src/loans/test_inspections.py` 387 | [395](../../src/loans/test_inspections.py#L395) |
| Protected dashboard cache regression | `src/loans/test_security.py` 84 | [87](../../src/loans/test_security.py#L87) |
