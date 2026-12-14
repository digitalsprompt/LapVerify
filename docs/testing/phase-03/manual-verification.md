# Phase 3 student manual verification

Use the disposable SQLite database below for all shell and browser checks. The [testing record](testing-record.md) contains the student observations and the remaining browser checks.

## Set up a disposable SQLite database

Run from the repository root. Keep this terminal open throughout and use `p3_manage` for each command, including when reopening the Django shell. This uses the existing local `.env` and writes to a new SQLite file in a temporary directory. The existing development database and accounts are untouched.

```sh
source .venv/bin/activate
cd src
p3_dir="$(mktemp -d)"
cat > "$p3_dir/p3_manual_settings.py" <<'PY'
import os

from config.settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ["LAPVERIFY_P3_DB"],
    }
}
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1"]
PY
p3_manage() {
    LAPVERIFY_P3_DB="$p3_dir/phase3.sqlite3" PYTHONPATH="$p3_dir" python manage.py "$@" --settings=p3_manual_settings
}
p3_manage shell -c "from django.conf import settings; print(settings.DATABASES['default']['NAME'])"
```

Confirm that Django prints a path to `phase3.sqlite3` inside the temporary directory. Then run:

```sh
p3_manage migrate
p3_manage configure_roles
p3_manage shell -i python
```

Paste this setup once at the Python prompt. Include a blank line after the indented block. The fixtures mirror your usernames and roles in the disposable database. The Django admin flag on the two ineligible fixtures lets you exercise the separate LapVerify role gate.

```python
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction

with transaction.atomic():
    users = get_user_model().objects
    students = Group.objects.get(name="Student")
    staff_group = Group.objects.get(name="Staff")
    femi = users.create_user(username="femi")
    staff = users.create_user(username="staff", is_staff=True)
    conflict = users.create_user(username="demo_conflict", is_staff=True)
    users.create_user(username="demo_unauthorised", is_staff=True)
    users.create_user(username="admin", is_staff=True, is_superuser=True)
    femi.groups.add(students)
    staff.groups.add(staff_group)
    conflict.groups.add(students, staff_group)

```

## Verify the database interactively

Paste this helper once, ending the definition with a blank line. For each prohibited operation, any unexpected success raises an assertion inside the transaction and rolls back the write. Expected exceptions are caught after the transaction rolls back.

```python
from datetime import date
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from loans.models import InspectionComponent, InspectionType, ItemCondition, Laptop, Loan, LoanStatus

def expect_rejection(test_id, expected_error, operation):
    try:
        with transaction.atomic():
            operation()
            raise AssertionError(f"{test_id} unexpectedly succeeded. The write was rolled back.")
    except expected_error as error:
        print(test_id, type(error).__name__, str(error))

```

Run each block in order. Record the observed outcomes under P3-S08 in the testing record.

### P3-DB01 · Create and retrieve a laptop

```python
Laptop.objects.create(asset_tag="P3-MANUAL-001", manufacturer="Example", model="Training Laptop")
laptop = Laptop.objects.get(asset_tag="P3-MANUAL-001")
print(laptop.pk, laptop.asset_tag, laptop.manufacturer, laptop.model, laptop.status)
```

**Expected** — A laptop ID followed by `P3-MANUAL-001 Example Training Laptop AVAILABLE`.

**Evidence** — The ID and retrieved details.

### P3-DB02 · Reject a duplicate asset tag

```python
expect_rejection("P3-DB02", IntegrityError, lambda: Laptop.objects.create(asset_tag=laptop.asset_tag, manufacturer="Example", model="Duplicate"))
print(Laptop.objects.filter(asset_tag=laptop.asset_tag).count())
```

**Expected** — `IntegrityError` for the asset tag uniqueness rule, then a count of `1`.

**Evidence** — The error and count.

### P3-DB03 · Create and retrieve a loan linked to the laptop and student

```python
loan = Loan.objects.create(laptop=laptop, student=femi, created_by=staff, expected_return_date=date(2099, 1, 15))
loan = laptop.loans.get(pk=loan.pk)
print(loan.pk, loan.laptop.asset_tag, loan.student.username, loan.created_by.username, loan.status)
```

**Expected** — A loan ID followed by `P3-MANUAL-001 femi staff PENDING_COLLECTION`.

**Evidence** — The ID, asset tag, account names and status.

### P3-DB04 · Reject a second unfinished loan for the laptop

```python
expect_rejection("P3-DB04", IntegrityError, lambda: laptop.loans.create(student=femi, created_by=staff, expected_return_date=date(2099, 2, 15), status=LoanStatus.ACTIVE))
print(laptop.loans.count())
```

**Expected** — `IntegrityError` for the one-unfinished-loan rule, then a count of `1`.

**Evidence** — The error and count.

### P3-DB05 · Reject a second collection inspection for the same loan

```python
inspection = loan.inspections.create(inspected_by=femi, inspection_type=InspectionType.COLLECTION)
print(inspection.pk, inspection.inspection_type)
expect_rejection("P3-DB05", IntegrityError, lambda: loan.inspections.create(inspected_by=femi, inspection_type=InspectionType.COLLECTION))
print(loan.inspections.filter(inspection_type=InspectionType.COLLECTION).count())
```

**Expected** — An inspection ID and `COLLECTION`, then `IntegrityError` for the duplicate inspection type and a count of `1`.

**Evidence** — The inspection ID, error and count.

### P3-DB06 · Reject a duplicate component within the inspection

```python
item = inspection.items.create(component=InspectionComponent.SCREEN_DISPLAY, condition=ItemCondition.GOOD)
print(item.pk, item.component, item.condition)
expect_rejection("P3-DB06", IntegrityError, lambda: inspection.items.create(component=InspectionComponent.SCREEN_DISPLAY, condition=ItemCondition.MINOR_DAMAGE))
print(inspection.items.filter(component=InspectionComponent.SCREEN_DISPLAY).count())
```

**Expected** — An item ID and `SCREEN_DISPLAY GOOD`, then `IntegrityError` for the duplicate component and a count of `1`.

**Evidence** — The item ID, error and count.

### P3-DB07 · Protect referenced records against deletion

```python
expect_rejection("P3-DB07 laptop", ProtectedError, laptop.delete)
expect_rejection("P3-DB07 student", ProtectedError, femi.delete)
expect_rejection("P3-DB07 loan", ProtectedError, loan.delete)
expect_rejection("P3-DB07 inspection", ProtectedError, inspection.delete)
```

**Expected** — Four `ProtectedError` lines. The loan references the laptop and student, the inspection references the loan, and the item references the inspection.

**Evidence** — The four errors and the linked records retrieved in the next check.

### P3-DB08 · Confirm persistence after closing the Django shell

Run `exit()` at the Python prompt. In the same terminal, run `p3_manage shell -i python` again. Paste:

```python
from loans.models import Laptop

laptop = Laptop.objects.get(asset_tag="P3-MANUAL-001")
loan = laptop.loans.get()
inspection = loan.inspections.get()
item = inspection.items.get()
print(laptop.pk, loan.pk, inspection.pk, item.pk)
print(laptop.asset_tag, loan.student.username, loan.status, inspection.inspection_type, item.component, item.condition)
```

**Expected** — The same four IDs and `P3-MANUAL-001 femi PENDING_COLLECTION COLLECTION SCREEN_DISPLAY GOOD`.

**Evidence** — The shell exit and restart, followed by the printed IDs and persisted values.

## Start the server for browser checks

Run `exit()` to leave the Django shell. Set passwords for the disposable accounts when prompted. Keep passwords and session tokens out of retained evidence.

```sh
p3_manage changepassword admin
p3_manage changepassword femi
p3_manage changepassword staff
p3_manage changepassword demo_unauthorised
p3_manage changepassword demo_conflict
p3_manage runserver 127.0.0.1:8000
```

## Verify in a browser

Use `http://127.0.0.1:8000` throughout. Start a private session or log out between accounts. The browser Network tab can confirm HTTP status codes.

| Test ID | Steps | Expected result |
| --- | --- | --- |
| P3-S01 | Open `/dashboard/` with no session. | Redirect to `/login/?next=/dashboard/`. |
| P3-S02 | Open `/login/` and sign in as `femi`. | `/dashboard/` displays LapVerify, the username, Student and **Log out**. |
| P3-S03 | In a clean session, sign in at `/login/` as `staff`. | The dashboard displays the username and Staff. |
| P3-S04 | In a clean session, submit the student username with an incorrect password. | Login displays a credential error. A subsequent visit to `/dashboard/` still redirects to login. |
| P3-S05 | Sign in separately as `demo_unauthorised` and `demo_conflict`. Follow the 403 retest steps below for each account. | Each account authenticates, receives HTTP 403 at `/dashboard/`, and can log out directly from the error page. |
| P3-S06 | While signed in as the student, open `/logout/` directly. Then return to `/dashboard/`, click **Log out**, and reopen `/dashboard/`. | Direct GET returns 405 without logging out. The button submits POST and returns to the homepage. The dashboard then redirects to login. |
| P3-S07 | Sign in as `staff` and open `/admin/loans/loan/`. Open the demo loan. In a separate session, repeat the list URL as `demo_unauthorised`. | Staff can read the demo loan. No save or delete control is available. The no-role account receives HTTP 403 despite having Django's admin flag. |
| P3-S08 | Run P3-DB01 through P3-DB08 in **Verify the database interactively**. | Linked records are available in the new process, and the prohibited writes are rejected. |

## Retest the 403 correction

1. Start a private browser session and sign in at `/login/` with the no-role account. Use the disposable demo_unauthorised account.
2. Confirm that `/dashboard/` returns HTTP 403 in the Network tab and shows **Access Denied**, the permission message, **Log out**, and **Return to homepage**. Check that no dashboard data is visible.
3. Open **Return to homepage** and confirm it loads. Reopen `/dashboard/` and click **Log out** on the error page. Confirm that the browser sends `POST /logout/` and lands on the public homepage with **Log in** visible.
4. Reopen `/dashboard/`. Confirm that it redirects once to `/login/?next=/dashboard/` and displays the login form.
5. Repeat with the conflicting-role account and record both outcomes under P3-S05 in the testing record.

## Verify read-only Django admin access

Use a clean private session for each account and use the Network tab to confirm statuses. Record these checks under P3-S07.

| Test ID | Purpose | Exact browser steps | Expected result | Evidence to retain |
| --- | --- | --- | --- | --- |
| P3-ADM01 | Verify Staff can read all four models | Sign in as `staff` at `http://127.0.0.1:8000/admin/login/`. Open `/admin/loans/laptop/`, `/admin/loans/loan/`, `/admin/loans/inspection/` and `/admin/loans/inspectionitem/`. Open the fictional record in each list. | Lists and details return 200. No Add, Save or Delete controls appear. | List and detail paths and statuses, plus screenshots of the read-only controls or detail pages. |
| P3-ADM02 | Verify direct add and delete pages are blocked | As `staff`, visit `/admin/loans/loan/add/` and `/admin/loans/loan/<loan-id>/delete/`, using the ID from P3-DB03. | Both return 403. | Request paths and statuses. |
| P3-ADM03 | Verify the role gate after Django admin admission | Sign in separately at `/admin/login/` as `demo_unauthorised`, `demo_conflict` and `admin`. Open `/admin/loans/loan/` directly as each account. | Each can enter Django admin but receives 403 from the loan list. The disposable `admin` is a superuser without the LapVerify Staff role. | Username and status for each attempt. |
| P3-ADM04 | Verify Student lacks Django admin admission | Sign in as `femi` at `/login/`, then open `/admin/loans/loan/`. | Django redirects to the admin login page. | Request status and redirect destination. |
