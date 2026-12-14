# Phase 5 student manual verification

The testing record contains the student checks already completed. Use a fresh disposable SQLite database and fictional equipment for the consolidated verification session. Keep separate browser profiles for Staff and each Student. For P5-S02, confirm that the dashboard shows `p5_other` before attempting the foreign collection. [Student observations](testing-record.md#student-executed-verification)

## Set up the session

Follow **Set up a disposable SQLite database** in the Phase 3 guide through the command that prints the temporary database path. Run the commands below in that same terminal. Use a fresh temporary database and skip the Phase 3 fixtures. [Disposable settings setup](../phase-03/manual-verification.md#set-up-a-disposable-sqlite-database)

```sh
p3_manage migrate
p3_manage configure_roles
p3_manage shell <<'PY'
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

users = get_user_model().objects
students = Group.objects.get(name="Student")
users.create_user(username="p5_staff").groups.add(Group.objects.get(name="Staff"))
users.create_user(username="p5_student").groups.add(students)
users.create_user(username="p5_other").groups.add(students)
PY
p3_manage changepassword p5_staff
p3_manage changepassword p5_student
p3_manage changepassword p5_other
p3_manage runserver 127.0.0.1:8000
```

Use different local passwords at the prompts. Sign in at `http://127.0.0.1:8000/login/` and open `/dashboard/`. In the Staff profile, register assets `P5-MANUAL-A` and `P5-MANUAL-B` with manufacturer **Example** and model **Training Laptop**. Allocate both to `p5_student` for today or later. The inventory should show **Reserved** and both loans should show **Pending collection**. Keep each laptop and loan URL from the dashboard links.

A loan detail link has the form `/dashboard/loans/<loan-id>/`, and a laptop detail link has the form `/dashboard/laptops/<laptop-id>/`. The forms below POST to the listed routes using the corresponding IDs.

## Scenario C · Check that invalid and unauthorised requests are rejected

Run these checks against Loan A before valid collection, then finish the repeated submission check immediately after collection in Scenario A. Use the browser Network tab for response codes.

For test requests, define this helper in the developer console while on a LapVerify dashboard page in each profile used. It sends the CSRF token from the signed-in page and logs the response status. Replace `LOAN_A_ID` with the numeric ID from the Staff dashboard.

```js
const loanA = LOAN_A_ID;
const csrf = document.querySelector('input[name="csrfmiddlewaretoken"]').value;
const send = (action, data = new FormData()) => fetch(`/dashboard/loans/${loanA}/${action}/`, {
  method: 'POST',
  headers: {'X-CSRFToken': csrf},
  body: data,
}).then(response => {
  console.log(response.status);
  return response.text();
});
```

| Test ID | Steps | Expected result |
| --- | --- | --- |
| P5-S01 | As `p5_student` on Loan A's detail page, leave one condition blank and try **Submit collection inspection**. Then take a copy of the form using the command below and send one `NOT_TESTED` condition. | The browser blocks the blank field. Django rejects `NOT_TESTED` with a validation error and the loan stays **Pending collection**. |
| P5-S02 | As `p5_other`, call `await send('collect')` from the dashboard. As `p5_student`, call `await send('return')` and `await send('review')` from Loan A's detail page. | The other Student's POST receives **404**. The owner's Staff-only POSTs each receive **403**. No inspection or review is recorded by these requests. |
| P5-S03 | As Staff on Loan A's detail page, call the early review command below. | The response explains that the loan is ineligible for final review. The loan remains **Pending collection** and the laptop **Reserved**. |
| P5-S04 | After successful collection in Scenario A, call `await send('collect', validCollection)` from the original Student tab as described below. | A valid replay is rejected. The loan stays **Active** and the original inspection appears once. |

For P5-S01, run this in the owner's browser console on the Loan A detail page after selecting **Good** for the other four components.

```js
const invalidCollection = new FormData(document.querySelector('form[action$="/collect/"]'));
invalidCollection.set('condition_POWER_OPERATION', 'NOT_TESTED');
console.log((await send('collect', invalidCollection)).includes('Select a valid choice'));
```

For P5-S03, run this in Staff's browser console.

```js
const earlyReview = new FormData();
earlyReview.set('outcome', 'AVAILABLE');
console.log((await send('review', earlyReview)).includes('not eligible for final review'));
```

## Scenario A · Unchanged condition

| Test ID | Steps | Expected result |
| --- | --- | --- |
| P5-S05 | As `p5_student`, select **Good** for all five components on Loan A. For the P5-S04 replay, keep this tab open and copy the valid form with the command below. Submit collection from a second tab with the same five selections. Open the collection record. | Loan **Active**, laptop **On loan**, one Collection inspection with five items and its timestamp. |
| P5-S06 | As Staff, open Loan A, select **Good** for all five return conditions and submit. Inspect the comparison and laptop status. | Loan **Awaiting return review**, laptop **Under review**. The comparison shows **0 changed** and **5 unchanged**. |
| P5-S07 | Review the record and choose **Available**. Submit without review notes. Verify both the closed loan and inventory. | Loan **Closed** and laptop **Available**. Staff's final outcome and review timestamp are recorded. |

Before the second tab submits collection, run the following once in the original tab, which still has the completed but unsubmitted form. After submitting in the second tab, run the P5-S04 replay command in the original tab. Refresh it to verify the persisted record.

```js
const validCollection = new FormData(document.querySelector('form[action$="/collect/"]'));
```

## Scenario B · Changed condition

| Test ID | Steps | Expected result |
| --- | --- | --- |
| P5-S08 | As `p5_student`, open Loan B. Set **Body / hinges** to **Minor damage** and note an existing scuff. Set the other four components to **Good** and submit collection. | Loan **Active** and laptop **On loan**. The saved collection shows the existing scuff. |
| P5-S09 | As Staff, return Loan B with **Major damage** for **Body / hinges**, **Missing** for **Charger / accessories**, and **Good** for the other three. Add an observation on the body component and submit. | Loan **Awaiting return review** and laptop **Under review**. Exactly **2 changed** and **3 unchanged**. The two condition changes and changed wording are visible. |
| P5-S10 | Choose **Maintenance** and submit once with blank notes, then add `Inspect body damage and replace missing charger before reissue.` and resubmit. | Blank notes are rejected. The valid review closes the loan and sets the laptop to **Maintenance**. Both historical inspection records are still accessible. |
| P5-S11 | As Staff, open the laptop detail, check suitability for reuse and submit **Clear maintenance**. Reopen Loan B as `p5_student`. | Laptop **Available**, loan still **Closed**, and historical review outcome still **Maintenance**. The owner can see both inspections, the comparison and the review. |

Record observed status transitions, comparison counts, and rejection statuses under P5-S01 through P5-S11. Omit passwords and CSRF tokens. Stop the server with Control-C. [Testing record](testing-record.md)
