# Final student browser verification

Perform these outstanding personal checks in one session. Use fictional accounts and a fresh temporary SQLite database. Record your actual result in each **Pending** cell and keep the listed evidence. Earlier student passes remain in their original records. The independent results belong to Codex. [Phase 6 record](testing-record.md)

## Start a disposable local instance

From the repository root, run the following in one terminal. The generated settings use a separate database and `DEBUG=False`. The `--insecure` development-server flag serves local static assets on loopback for this exercise. Use private passwords when prompted.

```sh
source .venv/bin/activate
cd src
p6_dir="$(mktemp -d)"
cat > "$p6_dir/p6_manual_settings.py" <<'PY'
import os
from config.settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ["LAPVERIFY_P6_DB"],
    }
}
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
PY
p6_manage() {
    LAPVERIFY_P6_DB="$p6_dir/phase6.sqlite3" PYTHONPATH="$p6_dir" python manage.py "$@" --settings=p6_manual_settings
}
p6_manage shell -c 'from django.conf import settings; print(settings.DATABASES["default"]["NAME"], settings.DEBUG)'
```

Confirm the displayed path ends in the temporary `phase6.sqlite3` and debug shows `False`. Then run:

```sh
p6_manage migrate
p6_manage configure_roles
p6_manage shell <<'PY'
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

users = get_user_model().objects
staff = Group.objects.get(name="Staff")
students = Group.objects.get(name="Student")
users.create_user(username="p6_staff", is_staff=True).groups.add(staff)
users.create_user(username="p6_student").groups.add(students)
users.create_user(username="p6_other").groups.add(students)
users.create_user(username="p6_unauthorised", is_staff=True)
users.create_user(username="p6_conflict", is_staff=True).groups.add(students, staff)
users.create_user(username="p6_admin", is_staff=True, is_superuser=True)
PY
for p6_account in p6_staff p6_student p6_other p6_unauthorised p6_conflict p6_admin; do
    p6_manage changepassword "$p6_account" || break
done
p6_manage runserver --insecure 127.0.0.1:8000
```

Use `http://127.0.0.1:8000` throughout. Use separate browser profiles for Staff, the owner and the other Student, or log out and confirm the new account's dashboard identity before acting. Keep the Network tab open with **Preserve log** enabled for redirects. Capture the visible result or method and status, keeping request headers, cookies, tokens and passwords out of screenshots.

## 1 · Entry and denial logout

| Test ID | Browser action | Expected | Evidence | Actual result |
| --- | --- | --- | --- | --- |
| P3-S01 | In a clean browser session open `/dashboard/` | Redirect to `/login/?next=/dashboard/` | Network redirect and login URL | Pending |
| P3-S05 | Use `/login/` separately as `p6_unauthorised` and `p6_conflict`. On each denied dashboard, use **Return to homepage**, then reopen `/dashboard/` | Both get HTTP 403 and see **Access Denied** with **Log out** and **Return to homepage**. The public homepage opens | 403 page or status annotated with the account used | Pending |
| P3-S06 | For each denied session, visit `/logout/` directly, then reopen the denied dashboard and click **Log out**. Reopen `/dashboard/` once more | GET logout returns 405 and leaves the session active. POST logout goes to the homepage with **Log in**. The next dashboard request redirects to login once | Network method and status sequence, plus final login URL | Pending |
| P7-S01 | Sign in as `p6_student` and open `/dashboard/` with Network open. Select that document request and filter response headers for `Cache-Control` | The header contains `private` and `no-store` | Record only the Cache-Control value, without cookie or request headers | Pending |

## 2 · Registration, stale allocation and cancelled history

Sign in as `p6_staff` at `/login/`. Use the forms on `/dashboard/`. Laptop detail URLs are `/dashboard/laptops/<laptop-id>/` and loan details are `/dashboard/loans/<loan-id>/`. Keep the links from the rendered dashboard.

| Test ID | Browser action | Expected | Evidence | Actual result |
| --- | --- | --- | --- | --- |
| P4-S01 | Register `P6-MANUAL-A` with manufacturer **Example**, model **Training Laptop**, blank serial. Open its asset link and change model to **Training Laptop A** | Original and updated descriptions appear with status Available | Capture the original and updated rows with the same tag | Pending |
| P4-S02 | Try to register that same tag with manufacturer **HP**, model **EliteBook**. Then open a fresh dashboard | Duplicate validation, one matching row, and **Example Training Laptop A** still visible | Capture validation and the inventory row separately | Pending for the original-value comparison |
| P4-S06 | Open two Staff dashboard tabs before allocation. In the first, allocate `P6-MANUAL-A` to `p6_student`, due today or later. In the stale tab, submit the original selection without refreshing | First request reserves the laptop. The stale request is rejected and only one loan exists for the asset | Stale-request validation and the persisted loan row | Pending |
| P4-S09 | Cancel that pending loan in the Staff dashboard and check both inventory and the allocation dropdown | The laptop is Available and selectable again | Available inventory status and dropdown option | Pending for dropdown reappearance |
| P4-S10 | Sign in as `p6_student` and open the original loan under **My loans** | The same loan remains visible as Cancelled | Student loan row and ID | Pending for Student history |
| P4-S07 | Open the cancelled loan's URL in the profile signed in as `p6_other` | Generic 404, with no asset details, role information or debug trace | URL and HTTP 404 in Network | Pending for debug-off response |

## 3 · Compare and complete two loans

As Staff, reallocate `P6-MANUAL-A` to `p6_student`. Register `P6-MANUAL-B` as **Example Training Laptop B** and allocate it to the same Student. Use today or a future due date. Record the **new** Loan A and Loan B IDs.

To run the pending rejection checks, use the console on a signed-in LapVerify dashboard page. This helper submits to the actual application with the token from the current page and prints only HTTP status. Define it in whichever profile the table directs. Replace `NEW_LOAN_A_ID` with the recorded numeric ID.

```js
const loanA = NEW_LOAN_A_ID;
const csrf = document.querySelector('input[name="csrfmiddlewaretoken"]').value;
const submitCheck = async (action, data = new FormData()) => {
    const response = await fetch(`/dashboard/loans/${loanA}/${action}/`, {
        method: 'POST',
        headers: {'X-CSRFToken': csrf},
        body: data,
    });
    console.log(response.status);
    return response.text();
};
```

| Test ID | Browser action | Expected | Evidence | Actual result |
| --- | --- | --- | --- | --- |
| P5-S02 | Confirm the dashboard username is `p6_other`, then run `await submitCheck('collect')` | HTTP 404 and no collection is recorded. Prior Student return and review denials are already documented | Show the signed-in identity and 404 method/status without headers | Pending for other-Student collection |
| P5-S03 | As Staff before collection, run `const early = new FormData(); early.set('outcome','AVAILABLE'); console.log((await submitCheck('review', early)).includes('not eligible for final review'));` | Console prints `true` for the rejection text. Loan stays Pending collection and laptop stays Reserved | Network request and unchanged dashboard statuses | Pending |
| P5-S04, P5-S05 | As `p6_student`, open Loan A, select **Good** for all five components and save the form in the console with `const originalCollection = new FormData(document.querySelector('form[action$="/collect/"]'));`. Submit collection in a second tab, then run `console.log((await submitCheck('collect', originalCollection)).includes('no longer eligible for collection'));` in the first | The first collection is stored and statuses become Active and On loan. Reused submission is rejected and the loan shows one collection inspection | Initial statuses, replay rejection and inspection record | Pending |
| P5-S06, P5-S07 | As Staff submit five **Good** return conditions on Loan A, check the comparison, then complete review with **Available** | Awaiting return review and Under review; **0 changed, 5 unchanged**; after review Closed and Available | Comparison and final review outcome with inventory status | Pending |
| P5-S08, P5-S09 | On Loan B, Student collects with **Minor damage** and observation `Existing scuff` for **Body / hinges**, with **Good** elsewhere. Staff returns it with **Major damage** and observation `Scuff is wider` for the body, **Missing** charger, and **Good** elsewhere | **2 changed, 3 unchanged**. Wording differs and is flagged independently. Loan and laptop await review | One screenshot showing the highlighted comparison rows and observation difference | Pending |
| P5-S10 | As Staff submit **Maintenance** with blank notes, then retry with `Inspect casing and replace charger before reissue.` | Blank notes are rejected. The valid review closes the loan and places the laptop in Maintenance | Notes validation and the final review outcome | Pending |
| P5-S11 | Open Laptop B in the Staff inventory, check the suitability box and submit **Clear maintenance**. In the owner profile reopen Loan B | Laptop Available, loan still Closed, historical review still Maintenance, both inspections stay visible | Available inventory and Student's original comparison and review | Pending |

For P5-S04, the first tab must remain on the filled collection form while the second tab submits its own copy. After the rejection, refresh and check the saved loan. P5-S01's browser-required field and server-side `NOT_TESTED` rejections were previously observed.

## 4 · Read-only Django admin

Run these checks after completing the inspection paths so the four domain models have records.

| Test ID | Browser action | Expected | Evidence | Actual result |
| --- | --- | --- | --- | --- |
| P3-S07 / P3-ADM01 | As `p6_staff`, open `/admin/loans/laptop/`, `/admin/loans/loan/`, `/admin/loans/inspection/` and `/admin/loans/inspectionitem/`. Open a fictional detail in each list | Each list and detail opens with no domain Add, Save or Delete control | Record the four paths/statuses and retain a representative detail screenshot | Pending for remaining detail and control checks |
| P3-S07 / P3-ADM02 | As Staff open `/admin/loans/loan/add/` and `/admin/loans/loan/<loan-id>/delete/` if another capture is needed | Both 403 | Existing student observations may be reused. If rerun, capture paths and statuses | Previously observed |
| P3-S07 / P3-ADM03 | Separately log in at `/admin/login/` as `p6_unauthorised`, `p6_conflict` and `p6_admin`. Open `/admin/loans/loan/` directly | Each returns 403 on the domain list | Record each exact account and status to resolve the unidentified prior denial | Pending for the no-role and conflicting-role accounts |
| P3-S07 / P3-ADM04 | As `p6_student`, open `/admin/loans/loan/` | Redirect to `/admin/login/` with an authorisation warning | Record the URL and warning if a new capture is needed | Previously observed |

The eight P3-S08 database checks already passed in the student session. Stop the server with Control-C after recording your results and screenshots.
