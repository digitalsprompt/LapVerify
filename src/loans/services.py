from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Exists, F, OuterRef
from django.utils import timezone

from .inspections import InspectionDataError, clean_notes, compare_conditions, completed_items, saved_items
from .models import Inspection, InspectionItem, InspectionType, Laptop, LaptopStatus, Loan, LoanStatus, ReviewOutcome
from .permissions import STAFF_ROLE, STUDENT_ROLE, get_application_role, is_lapverify_staff


UNFINISHED_STATUSES = (
    LoanStatus.PENDING_COLLECTION,
    LoanStatus.ACTIVE,
    LoanStatus.AWAITING_RETURN_REVIEW,
)


class LoanOperationError(Exception):
    """A loan operation could not safely be performed."""


def eligible_students():
    return get_user_model().objects.filter(
        is_active=True, groups__name=STUDENT_ROLE,
    ).exclude(groups__name=STAFF_ROLE)


def available_laptops():
    unfinished = Loan.objects.filter(laptop_id=OuterRef('pk'), status__in=UNFINISHED_STATUSES)
    return Laptop.objects.filter(status=LaptopStatus.AVAILABLE).filter(~Exists(unfinished))


def unreviewed_loans():
    return Loan.objects.filter(
        review_outcome__isnull=True,
        review_notes='',
        reviewed_by__isnull=True,
        reviewed_at__isnull=True,
        closed_at__isnull=True,
    )


def cancellable_loans():
    return unreviewed_loans().filter(
        status=LoanStatus.PENDING_COLLECTION,
        laptop__status=LaptopStatus.RESERVED,
        inspections__isnull=True,
        collected_at__isnull=True,
        returned_at__isnull=True,
    )


def returnable_loans():
    inspections = Inspection.objects.filter(loan_id=OuterRef('pk'))
    return unreviewed_loans().filter(
        status=LoanStatus.ACTIVE,
        laptop__status=LaptopStatus.ON_LOAN,
        collected_at__isnull=False,
        returned_at__isnull=True,
    ).filter(
        Exists(inspections.filter(inspection_type=InspectionType.COLLECTION)),
        ~Exists(inspections.filter(inspection_type=InspectionType.RETURN)),
    )


def reviewable_loans():
    return unreviewed_loans().filter(
        status=LoanStatus.AWAITING_RETURN_REVIEW,
        laptop__status=LaptopStatus.UNDER_REVIEW,
        collected_at__isnull=False,
        returned_at__gte=F('collected_at'),
    )


def maintenance_laptops():
    return Laptop.objects.filter(status=LaptopStatus.MAINTENANCE).exclude(
        loans__status__in=UNFINISHED_STATUSES,
    )


def allocate_loan(*, actor, laptop_id, student_id, expected_return_date):
    if not is_lapverify_staff(actor):
        raise PermissionDenied
    if expected_return_date is None or expected_return_date < timezone.localdate():
        raise LoanOperationError('Enter an expected return date of today or later.')

    try:
        with transaction.atomic():
            # Claim the laptop with the first statement inside the transaction.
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


def cancel_loan(*, actor, loan_id):
    if not is_lapverify_staff(actor):
        raise PermissionDenied

    try:
        with transaction.atomic():
            cancelled = cancellable_loans().filter(pk=loan_id).update(
                status=LoanStatus.CANCELLED, closed_at=timezone.now(),
            )
            if not cancelled:
                raise LoanOperationError('Only an eligible pending collection loan can be cancelled.')

            loan = Loan.objects.get(pk=loan_id)
            released = Laptop.objects.filter(
                pk=loan.laptop_id, status=LaptopStatus.RESERVED,
            ).exclude(loans__status__in=UNFINISHED_STATUSES).update(
                status=LaptopStatus.AVAILABLE, updated_at=timezone.now(),
            )
            if not released:
                raise LoanOperationError('The laptop state prevents safe cancellation.')

            return loan
    except (IntegrityError, OperationalError) as error:
        raise LoanOperationError('The database could not complete the cancellation. Try again.') from error


def _record_inspection(loan, actor, inspection_type, items, notes):
    inspection = Inspection.objects.create(
        loan=loan, inspected_by=actor, inspection_type=inspection_type, notes=notes,
    )
    InspectionItem.objects.bulk_create([
        InspectionItem(
            inspection=inspection, component=item.component, condition=item.condition,
            observations=clean_notes(item.observations),
        )
        for item in items.values()
    ])
    return inspection


def _set_laptop_status(laptop_id, current, target, timestamp):
    updated = Laptop.objects.filter(pk=laptop_id, status=current).update(
        status=target, updated_at=timestamp,
    )
    if not updated:
        raise LoanOperationError('The laptop state has changed. Refresh and try again.')


def submit_collection(*, actor, loan_id, items, notes=''):
    if get_application_role(actor) != STUDENT_ROLE:
        raise PermissionDenied
    owned = Loan.objects.filter(pk=loan_id, student_id=actor.pk)

    try:
        if not owned.exists():
            raise PermissionDenied
        checklist = completed_items(items)
        notes = clean_notes(notes)
        with transaction.atomic():
            now = timezone.now()
            # Claim the transition before reading or creating related records.
            claimed = cancellable_loans().filter(pk=loan_id, student_id=actor.pk).update(
                status=LoanStatus.ACTIVE, collected_at=now,
            )
            if not claimed:
                raise LoanOperationError('This loan is no longer eligible for collection inspection.')
            loan = owned.get()
            inspection = _record_inspection(loan, actor, InspectionType.COLLECTION, checklist, notes)
            _set_laptop_status(loan.laptop_id, LaptopStatus.RESERVED, LaptopStatus.ON_LOAN, now)
            return inspection
    except InspectionDataError as error:
        raise LoanOperationError(str(error)) from error
    except (IntegrityError, OperationalError) as error:
        raise LoanOperationError('The database could not record the collection. Refresh and try again.') from error


def submit_return(*, actor, loan_id, items, notes=''):
    if not is_lapverify_staff(actor):
        raise PermissionDenied

    try:
        checklist = completed_items(items)
        notes = clean_notes(notes)
        with transaction.atomic():
            now = timezone.now()
            claimed = returnable_loans().filter(pk=loan_id, collected_at__lte=now).update(
                status=LoanStatus.AWAITING_RETURN_REVIEW, returned_at=now,
            )
            if not claimed:
                raise LoanOperationError('This loan is not eligible for return inspection.')
            loan = Loan.objects.get(pk=loan_id)
            collection = loan.inspections.filter(inspection_type=InspectionType.COLLECTION).first()
            saved_items(loan, collection, InspectionType.COLLECTION)
            if collection.inspected_at > now:
                raise LoanOperationError('The collection inspection date is inconsistent.')
            inspection = _record_inspection(loan, actor, InspectionType.RETURN, checklist, notes)
            _set_laptop_status(loan.laptop_id, LaptopStatus.ON_LOAN, LaptopStatus.UNDER_REVIEW, now)
            return inspection
    except InspectionDataError as error:
        raise LoanOperationError(str(error)) from error
    except (IntegrityError, OperationalError) as error:
        raise LoanOperationError('The database could not record the return. Refresh and try again.') from error


def review_return(*, actor, loan_id, outcome, notes=''):
    if not is_lapverify_staff(actor):
        raise PermissionDenied
    if outcome not in ReviewOutcome.values:
        raise LoanOperationError('Select a valid review outcome.')

    try:
        notes = clean_notes(notes)
        with transaction.atomic():
            now = timezone.now()
            claimed = reviewable_loans().filter(pk=loan_id, returned_at__lte=now).update(
                status=LoanStatus.CLOSED, review_outcome=outcome, review_notes=notes,
                reviewed_by=actor, reviewed_at=now, closed_at=now,
            )
            if not claimed:
                raise LoanOperationError('This loan is not eligible for final review.')
            loan = Loan.objects.get(pk=loan_id)
            inspections = {record.inspection_type: record for record in loan.inspections.prefetch_related('items')}
            collection = inspections.get(InspectionType.COLLECTION)
            returned = inspections.get(InspectionType.RETURN)
            comparison = compare_conditions(loan, collection, returned)
            if returned.inspected_at > now:
                raise LoanOperationError('The return inspection date is inconsistent.')
            if (comparison.changed_count or outcome == ReviewOutcome.MAINTENANCE) and not any(
                character.isalnum() for character in notes
            ):
                raise LoanOperationError('Enter review notes explaining the condition changes or maintenance decision.')
            target = LaptopStatus.AVAILABLE if outcome == ReviewOutcome.AVAILABLE else LaptopStatus.MAINTENANCE
            _set_laptop_status(loan.laptop_id, LaptopStatus.UNDER_REVIEW, target, now)
            return loan
    except InspectionDataError as error:
        raise LoanOperationError(str(error)) from error
    except (IntegrityError, OperationalError) as error:
        raise LoanOperationError('The database could not close the loan. Refresh and try again.') from error


def clear_maintenance(*, actor, laptop_id, confirmed, expected_updated_at):
    if not is_lapverify_staff(actor):
        raise PermissionDenied
    if confirmed is not True:
        raise LoanOperationError('Confirm that the laptop is suitable for reuse.')

    try:
        cleared = maintenance_laptops().filter(pk=laptop_id, updated_at=expected_updated_at).update(
            status=LaptopStatus.AVAILABLE, updated_at=timezone.now(),
        )
        if not cleared:
            raise LoanOperationError('The laptop has changed or is ineligible for clearance. Refresh the laptop details and confirm again.')
    except (IntegrityError, OperationalError) as error:
        raise LoanOperationError('The database could not clear maintenance. Refresh and try again.') from error
