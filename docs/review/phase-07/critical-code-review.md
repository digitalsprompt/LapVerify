# Phase 7 critical code review

Reviewed the application at `f60e187` and the Phase 7 cache correction on Python 3.13.16 and Django 5.2.20. Excerpts and source links use the traditional-comment revision. The reported tests refer to the original Phase 7 review. Alternatives below are design options rather than implementations benchmarked in this project. [Phase 3 design](../../phase-03-design.md) · [Phase 6 traceability](../../testing/phase-06/requirements-traceability.md) · [Phase 7 retest](P7-automated-results.txt)

## A · Transactional loan allocation

**Purpose and original decision.** A Staff allocation must reserve one Available laptop and create one Pending collection loan as a single unit. Phase 4 kept SQLite and used a guarded write to acquire the reservation. `available_laptops()` checks status and excludes laptops that already have an unfinished loan. The conditional database constraint independently permits one Pending collection, Active or Awaiting return review loan per laptop. The extract begins at line 98. [Availability predicate](../../../src/loans/services.py#L34) · [Allocation service](../../../src/loans/services.py#L90) · [Unfinished-loan constraint](../../../src/loans/models.py#L106)

```python
with transaction.atomic():
    # Claim the asset before inserting the loan. A competing request
    # must still match availability, and a failed insert rolls back
    # the reservation.
    claimed = available_laptops().filter(pk=laptop_id).update(
        status=LaptopStatus.RESERVED, updated_at=timezone.now(),
    )
    if not claimed:
        raise LoanOperationError('Select an available laptop without an unfinished loan.')
```

**Strengths.** An old dashboard option cannot reserve a laptop after its state has changed. Checking the row count confirms that the transition actually occurred. Student eligibility is rechecked after the claim. If eligibility or the loan insert fails, the exception leaves `atomic()` and the earlier laptop write rolls back. The unique index guards the invariant even when another code path inserts a loan. A check followed by an unconditional save would leave a window for competing requests.

**Weaknesses and evidence.** SQLite serializes writers at the database level. A busy writer may force an unrelated request to retry, and the generic `OperationalError` message does not distinguish lock contention from other database faults. The main tests check eligibility, the expected date boundary, rollback after a failed insert and competing allocations. The Phase 6 HTTP run rejected a stale selection. Its 12 two-connection allocation rounds each produced one successful allocation and one guarded rejection. These were controlled local races rather than a sustained workload. [Allocation and failure tests](../../../src/loans/test_management.py#L128) · [Competing allocation test](../../../src/loans/test_management.py#L301) · [Phase 6 integration](../../testing/phase-06/P6-integration-results.txt) · [Phase 6 performance](../../testing/phase-06/P6-performance-results.txt) · [SQLite isolation](https://www.sqlite.org/isolation.html)

**Alternative and recommendation.** On PostgreSQL, obtain the laptop row with `select_for_update()` inside an atomic transaction, re-read eligibility under the lock, and keep the partial unique constraint. Transactions touching different laptops could proceed concurrently when they hold no other conflicting locks. Requests for the same laptop would wait or receive a lock error according to the chosen policy. This introduces operational costs for the database and requires consistent lock order plus deadlock or retry tests. The existing conditional-update approach could also be benchmarked on PostgreSQL. Keep SQLite for the local assessment and use measured contention and rollout requirements to decide whether to change backend or locking strategy. [PostgreSQL row-level locking](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS) · [PostgreSQL deadlocks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-DEADLOCKS) · [Django select_for_update](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update)

## B · Deterministic condition comparison

**Purpose and original decision.** Phase 5 derives comparison on read from the preserved collection and return records. `saved_items()` checks that records are persisted, have the requested type and belong to the loan. It also checks the collection inspector against the borrower. `completed_items()` rejects duplicate or unexpected components, untested conditions and incomplete checklists. Each row compares its two condition values and its two observation strings independently. The extract begins at line 85. [Checklist rules](../../../src/loans/inspections.py#L26) · [Snapshot checks](../../../src/loans/inspections.py#L42) · [Comparison and totals](../../../src/loans/inspections.py#L54) · [Comparison display](../../../src/templates/loan_inspections.html#L42)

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

**Strengths.** Keyed lookup makes the result independent of item insertion order. The order visible to the user follows the model choices. The sum of changed and unchanged conditions is five for any valid comparison. Observation-only differences remain visible and add zero to the condition-change count. The design uses the original persisted inputs, so a stored summary cannot drift out of sync. The dashboard prefetches the items and withholds the comparison when the pair fails validation. [Dashboard inspection context](../../../src/loans/views.py#L60)

**Weaknesses and evidence.** A string comparison can flag punctuation or wording changes that have no physical meaning. Condition labels also do not establish direction, severity, causation or responsibility. Invalid or incomplete historical snapshots become unavailable to normal review. There is no ordinary repair workflow for them, which preserves completed records while leaving privileged correction and audit outside the application. The tests cover reversed input order, zero, one and two changes, existing damage, wording-only changes and invalid pairs. In Phase 6, both complete flows produced the expected counts of zero and two changes. After prefetch, the five-component comparison used zero SQL and had a 0.024 ms local median. That timing excludes loading the records and rendering the page. [Comparison tests](../../../src/loans/test_inspections.py#L228) · [Independent lifecycle checks](../../testing/phase-06/P6-integration-results.txt) · [Measurement](../../testing/phase-06/P6-performance-results.txt)

**Alternative and recommendation.** Persisting a comparison could help bulk reporting or preserve the result under a named historical algorithm version. It would require a synchronization or recomputation policy. A weighted score would need a defensible calibration method and a declared purpose. Otherwise a precise-looking total could obscure which component changed and what the observer recorded. Five components and a required Staff decision make the current derived comparison proportionate. Introduce versioned reporting materialization only if a measured reporting workload or audit requirement justifies it.

## C · Authentication, authorisation and protected responses

**Purpose and original decision.** Phase 3 reused Django sign-in, session and CSRF middleware, with application roles derived from exact Student and Staff group membership. Active users in zero or both groups fail closed. The Student queryset is scoped before lookup, so a foreign loan receives the same generic 404 as an absent loan with debug disabled. The subsequent access check provides an additional policy guard. Staff-only actions and service methods check the actor on the server. The extract begins at line 48. [Settings middleware](../../../src/config/settings.py#L38) · [Role resolution](../../../src/loans/permissions.py#L10) · [Ownership helper](../../../src/loans/views.py#L48) · [Collection endpoint](../../../src/loans/views.py#L201)

```python
def loan_for_actor(request, role, loan_id):
    loans = Loan.objects.select_related('laptop', 'student')
    if role != STAFF_ROLE:
        loans = loans.filter(student=request.user)
    loan = get_object_or_404(loans, pk=loan_id)
    if not can_access_loan(request.user, loan):
        raise PermissionDenied
    return loan
```

**Strengths.** Hiding Staff buttons simplifies the Student view. A direct request still meets the route's role and ownership checks, POST restriction and CSRF middleware. CSRF validates request provenance and token, while the application authorises the particular account and operation. Django admin admission, the LapVerify Staff group and the domain model's view permission are separate gates. Admin add, edit and delete return denial for all four domain models. Production-style error tests also check that a foreign loan response omits fixture details. [Dashboard controls](../../../src/templates/dashboard.html#L109) · [Staff role checks](../../../src/loans/views.py#L185) · [Read-only admin](../../../src/loans/admin.py#L13) · [Lifecycle permission tests](../../../src/loans/test_inspections.py#L459)

**Weaknesses and evidence.** Role resolution queries groups in more than one layer, and the view and service each have a role check. This is understandable defence in depth, with a future risk of inconsistent policy edits. Role changes arriving while a request is already authorised are not a tested revocation guarantee. The login endpoint adds no application-specific rate limit or MFA. Inspection and review notes are escaped when rendered, but free text can still contain personal information intentionally entered by an authorised user. The Phase 7 regression also found that four rendered dashboard responses lacked a cache directive. The shared renderer now applies `never_cache`, covering protected GETs and form-error renders without affecting public assets. The before/after regression checked both `private` and `no-store`. These HTTP directives do not erase already displayed content or replace authorisation. [Dashboard renderer](../../../src/loans/views.py#L90) · [Cache regression](../../../src/loans/test_security.py#L87) · [Failure and retest](P7-automated-results.txt) · [Django cache decorator](https://docs.djangoproject.com/en/5.2/topics/http/decorators/#caching)

**Alternative and recommendation.** A central policy object or an object-permission backend may help if the application grows beyond two exclusive roles. It would still need scoped list queries, state validation and tests at every mutation endpoint. Keep the current explicit ownership predicate and service boundaries. Before public hosting, review deployment settings, login throttling and monitoring, group-administration privileges and the handling of free-text data. Require any new protected HTML renderer to preserve the cache policy. [Security and deployment review](quality-and-security-review.md)

## D · Confirmation and stale maintenance clearance

**Purpose and original decision.** Clearance releases a suitable Maintenance laptop with no unfinished loan while retaining the past review and inspections. Phase 5 reproduced a Staff POST with `confirmed=no` that changed the laptop to Available because the checkbox widget coerced the value to true. `clean_confirmed()` now requires the actual checked value `on`. Phase 6 reproduced an older checked form replayed after a second loan put the laptop into Maintenance again. A guard on current status and unfinished loans alone could not distinguish the two maintenance decisions. The form now includes the displayed modification timestamp and the one-statement write compares it against the saved timestamp. The extract begins at line 281. [Form and raw value check](../../../src/loans/forms.py#L107) · [Version supplied by the view](../../../src/loans/views.py#L113) · [Hidden version field](../../../src/templates/dashboard.html#L61) · [Clearance predicate](../../../src/loans/services.py#L82) · [Clearance operation](../../../src/loans/services.py#L275)

```python
try:
    # Match eligibility and freshness in one write, including after a
    # later maintenance decision returns the laptop to the same status.
    cleared = maintenance_laptops().filter(pk=laptop_id, updated_at=expected_updated_at).update(
        status=LaptopStatus.AVAILABLE, updated_at=timezone.now(),
    )
    if not cleared:
        raise LoanOperationError('The laptop has changed or is ineligible for clearance. Refresh the laptop details and confirm again.')
```

**Strengths.** The freshness check and transition happen in one SQL statement, so a laptop edit or lifecycle change cannot fit between a successful comparison and the update. The fix uses the existing schema and never edits previous loan outcomes. Phase 5 tests caught the false confirmation and showed the checked form working after correction. Phase 6 used two complete loan cycles, demonstrated the stale release on the old code and showed that the corrected form rejects it and accepts a fresh confirmation. Both regressions passed in Phase 7. [False confirmation regression](../../../src/loans/test_inspections.py#L377) · [Stale clearance regression](../../../src/loans/test_inspections.py#L395) · [Phase 5 failure trace](../../testing/phase-05/P5-automated-results.txt) · [Phase 6 failure trace](../../testing/phase-06/P6-automated-results.txt)

**Weaknesses.** An intervening identity edit also changes `updated_at`, so Staff must refresh even if the maintenance decision is unchanged. The timestamp is a freshness check and an authorised Staff user can submit the current value directly. It does not prove that the physical assessment occurred. There is no clearance actor, reason or append-only clearance event in the schema. Updates that bypass the ordinary services are outside this safeguard.

**Alternative and recommendation.** Pessimistic row locking can serialize the brief POST transaction on a backend such as PostgreSQL. The POST must still verify the decision the user saw, because the form could have been open for minutes before that transaction began. Keeping a row locked during the entire human review would harm availability. A dedicated monotonic revision or maintenance-event ID would give a clear freshness boundary independent of description edits. Keep the lightweight guard for the prototype. Introduce an explicit maintenance decision and clearance audit event if evidence retention or operational accountability becomes a requirement. [PostgreSQL row-level locking](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)

## E · Maintainability and performance

**Purpose and original decision.** The monolith keeps constraints in models, input validation in forms, lifecycle decisions in services and request handling in views. Templates display results and available actions. Shared predicates such as `cancellable_loans()` are reused for the dashboard and transition guard, and the same checklist validation supports submission and persisted comparison. Names such as `returnable_loans` and `review_return` identify domain actions. The extract begins at line 95. [Forms](../../../src/loans/forms.py#L51) · [Reusable state predicate](../../../src/loans/services.py#L50) · [Dashboard retrieval](../../../src/loans/views.py#L91)

```python
loans = Loan.objects.select_related('laptop', 'student').order_by('-created_at', '-pk')
context = {'application_role': role, 'selected_loan': loan}
if loan is not None:
    context.update(inspection_context(loan, role, inspection_form=inspection_form, review_form=review_form))
    if inspection_form is not None and 'inspection_form' not in context:
        messages.error(request, 'This loan is not eligible for the requested inspection.')
    if review_form is not None and 'review_form' not in context:
        messages.error(request, 'This loan is not eligible for final review.')
if role == STAFF_ROLE:
    loans = loans.annotate(can_cancel=Exists(cancellable_loans().filter(pk=OuterRef('pk'))))
```

**Strengths.** `select_related()` joins the loan's laptop and student, and the cancellation indicator uses an `Exists` expression within the list query. Prefetching pulls comparison items in one related query. Phase 6 used 30 laptops and 138 loans, then 150 laptops and 690 loans, on the same local SQLite environment. Staff dashboard requests used seven SQL statements at both sizes, and Student dashboard requests used four. Staff detail used twelve and Student detail eight. Those measurements show no query-count growth with row counts in those cases. [Inspection prefetch](../../../src/loans/views.py#L60) · [Phase 6 method and data](../../testing/phase-06/P6-performance-results.txt)

**Weaknesses and trade-offs.** Staff list output is unpaginated and remains present when viewing details or correcting a form. Phase 6 Staff HTML grew from **96,784** to **463,001 bytes** and median in-process response time from **12.820** to **47.085 ms**. Stable statement counts still leave growing database and template work. The view helper has multiple optional arguments for reused form rendering, and state names are repeated in the service's unfinished set and the schema constraint. Adding a state would require updating those together. Business errors deliberately keep database details out of user responses, but caught database errors lack consistent structured operational logs. [Loan list rendering](../../../src/templates/dashboard.html#L108) · [State set](../../../src/loans/services.py#L16) · [Allocation exception handling](../../../src/loans/services.py#L117)

**Alternative and recommendation.** A separate API and frontend would offer an independent client deployment and a formal API contract, at the cost of more validation and session-handling surfaces. Splitting inventory and loans into separate services would also complicate transactions across data boundaries. Neither alternative solves the current unpaginated-query cost by itself. Keep one Django deployment and paginate inventory and loan history if typical datasets grow. Re-measure SQL count, HTML size, median and p95 using the same fixtures. Consider structured, redacted failure telemetry and narrowly scoped context helpers before any architectural split. [Local benchmark](../../testing/phase-06/P6-performance-results.txt) · [Prioritised improvements](limitations-and-recommendations.md)

## Three candidate excerpts for the recorded demonstration

| Excerpt | What to understand | Evidence to use |
| --- | --- | --- |
| Allocation guarded write at line 98 | Explain the guarded predicate, the meaning of zero updated rows and why creating the loan in the same atomic block matters. Relate the partial unique constraint to a stale or competing request. | Show the recorded failed-insert rollback and competing allocation checks. [Allocation source](../../../src/loans/services.py#L98) · [Rollback test](../../../src/loans/test_management.py#L190) · [Competing test](../../../src/loans/test_management.py#L301) |
| Deterministic comparison at line 85 | Explain why collection and return rows are paired by component ID, how completeness affects comparison, and why wording is flagged separately. | Use the observed zero-change and two-change outcomes and the reversed-order test. [Comparison source](../../../src/loans/inspections.py#L85) · [Comparison tests](../../../src/loans/test_inspections.py#L228) · [Independent scenarios](../../testing/phase-06/P6-integration-results.txt) |
| Version-aware clearance at line 284 | Explain why a confirmed checkbox and Maintenance status were insufficient across two loan cycles. Show how the expected timestamp participates in the conditional update and why history remains intact. | Use the recorded failing stale replay and passing fresh confirmation. [Clearance source](../../../src/loans/services.py#L284) · [Stale replay regression](../../../src/loans/test_inspections.py#L395) · [Phase 6 transcript](../../testing/phase-06/P6-automated-results.txt) |
