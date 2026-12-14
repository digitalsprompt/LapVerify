# Phase 4 student manual verification

The [testing record](testing-record.md) contains the 11–12 December student results and the remaining Phase 6 checks. Use a new disposable SQLite database and the fictional assets `P4-MANUAL-001` and `P4-MANUAL-002`.

## Set up the test accounts

From the repository root, follow the Phase 3 guide's disposable settings setup, including the command that prints the database path. Stop after `p3_manage migrate` and `p3_manage configure_roles`. Skip the Phase 3 fixtures and shell checks. If you still have a Phase 3 test session open, start from a new terminal so the setup creates a fresh database. [Disposable settings setup](../phase-03/manual-verification.md#set-up-a-disposable-sqlite-database)

Run the following in that same terminal. Create distinct local passwords at the prompts.

```sh
p3_manage shell -c "from django.contrib.auth import get_user_model; from django.contrib.auth.models import Group; users = get_user_model().objects; users.create_user(username='p4_staff').groups.add(Group.objects.get(name='Staff')); students = Group.objects.get(name='Student'); users.create_user(username='p4_student').groups.add(students); users.create_user(username='p4_other').groups.add(students)"
p3_manage changepassword p4_staff
p3_manage changepassword p4_student
p3_manage changepassword p4_other
p3_manage runserver 127.0.0.1:8000
```

Use `http://127.0.0.1:8000/login/`. Apply the steps in order. Use separate browser profiles for Staff and Student, or log out before switching. The Staff application role is sufficient for the dashboard.

## Verify the dashboard and loan lifecycle

| ID | Steps | Expected result |
| --- | --- | --- |
| P4-S01 | Sign in as `p4_staff`. Register asset tag `P4-MANUAL-001`, manufacturer `Example`, model `Training Laptop`. Leave serial blank. Open the asset tag to view its details and change the model to `Training Laptop A`. | Registration and update confirmations appear. The updated description appears and the status is **Available**. |
| P4-S02 | Try to register the same asset tag again with valid manufacturer and model. | The form rejects the duplicate and inventory still shows one matching laptop. |
| P4-S03 | Open two Staff tabs on the dashboard before allocating. In the first, allocate `P4-MANUAL-001` to `p4_student` using today or a later date. Save the loan detail URL for later. | The dashboard shows a success message and the loan is **Pending collection**. |
| P4-S04 | Check the first tab's inventory and allocation choices. | The laptop is **Reserved** and is no longer offered for new allocation. |
| P4-S05 | In a separate profile sign in as `p4_student`. Open the loan from **My loans**. | The assigned asset, model, due date and **Pending collection** status appear. Staff controls are absent. |
| P4-S06 | Return to the second Staff tab without refreshing. Submit the stale allocation form for the same laptop. | The form rejects the laptop and only one loan exists for the asset. |
| P4-S07 | As Staff, register `P4-MANUAL-002` and allocate it to `p4_other`. Copy that loan's detail URL. In the Student profile signed in as `p4_student`, open it and then try the cancellation POST below. | The other loan is absent from **My loans** and its URL returns 404. The cancellation POST returns 403. Both loans stay pending. |
| P4-S08 | In the Staff dashboard, click **Cancel loan** for `P4-MANUAL-001`. | A success message appears and the loan status becomes **Cancelled**. |
| P4-S09 | Check the inventory and allocation selector. | `P4-MANUAL-001` is **Available** and can be selected again. |
| P4-S10 | Open the original loan detail URL as Staff and then as `p4_student`. | Both can still view that same historical loan with status **Cancelled**. |

For P4-S07, on the Student dashboard use your browser developer console. Substitute the numeric ID of the Student's own pending loan from P4-S03. The check uses the current page's CSRF token so the request reaches the Staff authorisation check.

```js
const token = document.querySelector('[name=csrfmiddlewaretoken]').value;
fetch('/dashboard/loans/REPLACE_WITH_OWN_LOAN_ID/cancel/', {
  method: 'POST',
  headers: {'X-CSRFToken': token},
}).then(response => console.log(response.status));
```

Record the observed results against P4-S01 through P4-S10 in the [testing record](testing-record.md). The asset tags, loan IDs, statuses and denial codes are enough to identify these checks. Stop the local server with Control-C when finished.
