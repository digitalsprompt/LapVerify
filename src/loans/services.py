from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .models import Laptop, LaptopStatus, Loan, LoanStatus
from .permissions import STAFF_ROLE, STUDENT_ROLE, is_lapverify_staff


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


def cancellable_loans():
    return Loan.objects.filter(
        status=LoanStatus.PENDING_COLLECTION,
        laptop__status=LaptopStatus.RESERVED,
        inspections__isnull=True,
        collected_at__isnull=True,
        returned_at__isnull=True,
        review_outcome__isnull=True,
        review_notes='',
        reviewed_by__isnull=True,
        reviewed_at__isnull=True,
        closed_at__isnull=True,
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
