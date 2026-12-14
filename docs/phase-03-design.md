# LapVerify Phase 3 design

## Agreed scope

The project remains a Django 5.2 monolith under `src/`, using Python 3.13, Django templates, local Bootstrap, SQLite and Django's built-in User model. The public homepage stays available. The application has a separate login page and one protected dashboard. Application roles come from the Student and Staff groups. Students can be authorised for their own loans, and staff can inspect application records in the read-only admin when separately admitted to Django admin.

Loan allocation and lifecycle changes belong to Phase 4. Recording return inspections and comparing conditions for human review belong to Phase 5. There are no operational loan or inspection routes in Phase 3. These are the agreed design decisions reproduced in the supplied Phase 3 brief. No separate Phase 1 amendment file was present in the repository.

## Relationships and integrity

| Record | Relationships and constraints |
| --- | --- |
| Laptop | A unique non-empty asset tag identifies each device. A supplied serial number is unique. An absent serial is stored as SQL `NULL`, so multiple devices can omit it. An empty string passed directly to the ORM is rejected. The status defaults to Available. |
| Loan | References one laptop, one student, one creating user and an optional reviewer. A partial unique constraint permits only one Pending collection, Active or Awaiting return review loan per laptop. Closed and Cancelled loans remain in history. A loan defaults to Pending collection. |
| Inspection | References one loan and one inspecting user. Each loan can have one Collection inspection and one Return inspection. |
| InspectionItem | References one inspection. Each component can appear once per inspection and may appear again in the other inspection. |

Choice fields use `TextChoices` and database checks. Optional review outcomes can be null. Foreign keys use Django's `PROTECT` deletion policy so ORM deletion cannot remove referenced laptops, loans, inspections or users. Django admin disables creation, updates and deletion for all four models in Phase 3. Privileged shell or database access can still change records within the applicable constraints. The design does not provide a tamper-proof audit log.

- **Database constraints** reject invalid stored values and duplicates, including writes through `update()` or concurrent attempts to create unfinished loans. The partial unique index works on the selected SQLite backend.
- **Model validation** gives errors before persistence when callers explicitly invoke `full_clean()`. Django's `save()` does not invoke it automatically.
- **Form validation** handles input and presents field errors. A Django model form converts the optional blank serial field to null. Phase 3 has an authentication form and no transactional forms.
- **Service rules** will coordinate actor permissions, state transitions and related writes in later phases. The schema alone does not guarantee that laptop status matches a loan state, that dates follow lifecycle order or that inspections are complete.

A separate reservation table or a pre-save-only duplicate check would add coordination or leave a race between writes. The partial unique constraint expresses the agreed invariant directly and still permits terminal loan history.

## Authentication and access

Django's built-in login uses the username and password form and Django's configured password hashers. The dashboard is the sole post-login destination. Login and logout use CSRF protection. Logout changes the session by POST and redirects to the public homepage. Anonymous dashboard requests redirect to login. Authenticated users with neither application role or both roles receive HTTP 403.

`configure_roles` is idempotent. It sets the exact Phase 3 permission policy for both managed groups and preserves their memberships. Student receives no global model permission because a model-level grant cannot express ownership. Staff receives the four domain view permissions. The reusable checks enforce exclusive role membership and compare the borrower's ID for student loan access. No loan URL exposes records in Phase 3.

The LapVerify Staff role and Django's `is_staff` flag serve different purposes. To view the four domain models in admin, an account needs admission to Django admin, the exclusive Staff role and the relevant model view permission. Admin write endpoints are denied. This keeps staff dashboard access separate from Django administration and leaves transactional writes for later services.

The delivered settings are for local development. Production hosting, HTTPS and deployment hardening are outside the Phase 3 verification.

## Phase 5 extension

The model definitions and constraints above remain in use. Operational services now enforce inspection completeness and coordinate the lifecycle beyond allocation.

| Operation | Required loan and laptop state | Actor | Successful loan and laptop state |
| --- | --- | --- | --- |
| Collection inspection | Pending collection and Reserved. No earlier inspection or later activity | Active Student owner | Active and On loan |
| Return inspection | Active and On loan. Complete collection and no return or review | Active Staff | Awaiting return review and Under review |
| Final review | Awaiting return review and Under review. Two complete inspections and no prior review | Active Staff | Closed and Available or Maintenance |
| Maintenance clearance | Maintenance laptop with no unfinished loan | Active Staff confirming suitability | Available laptop. Historical loan and review are preserved |

Both inspection forms require a tested condition for each component. The options are tied to fixed component IDs and blank fields have no default selection. The server rejects repeated and unexpected fields and revalidates completeness in the service. Existing notes and observations are optional text fields with no schema-level maximum length. The application retains Django's request limits. Completed inspections have no dashboard edit or delete operation. The read-only admin policy still applies, and direct database access remains outside this protection.

Comparison validates that both complete records belong to the same loan and are of the correct types, then matches items by component ID in the order defined by the model choices. Only a difference in the recorded condition contributes to the changed count. Different observations are shown separately for Staff consideration. Counts convey recorded differences, with no severity score or liability conclusion. An incomplete or inconsistent pair prevents comparison and review.

Staff selects an outcome even when all conditions match. Review notes must contain at least one letter or digit after trimming when any condition changed or the outcome is Maintenance. Text-only observation differences do not trigger that rule. The existing reviewer, review time and closure time record the decision. Maintenance clearance updates the current status and laptop modification timestamp. The schema has no dedicated clearance actor, reason or audit event.

A conditional loan update starts each inspection or review transaction and checks the current loan and laptop states. It acquires the SQLite write transaction before the service validates related records and performs the remaining writes. An invalid snapshot, a constraint conflict or a failed later write rolls the transition back. The unique inspection and item constraints guard duplicate rows. SQLite serializes writers and may reject a competing write with a lock error. The tested two-connection case is narrower than production load or a deployment-scale concurrency guarantee.

## Phase 6 clearance safeguard

A Staff clearance confirmation is scoped to the laptop modification timestamp displayed on its detail page. The single conditional update requires the submitted timestamp to match the current record as well as checking Maintenance status and the absence of an unfinished loan. An intervening update requires a refresh and new confirmation, including when an earlier loan cycle was completed and a later review returned the laptop to Maintenance. The existing timestamp is sufficient for the guard. Historical reviews remain unchanged. [Phase 6 verification](testing/phase-06/testing-record.md)
