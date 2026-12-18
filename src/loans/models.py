# Keep inventory, loans and inspection history. Database constraints
# protect records, and services enforce rules spanning several records.

from django.conf import settings
from django.db import models


# Track availability from reservation to review and clearance.
class LaptopStatus(models.TextChoices):
    AVAILABLE = 'AVAILABLE', 'Available'
    RESERVED = 'RESERVED', 'Reserved'
    ON_LOAN = 'ON_LOAN', 'On loan'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under review'
    MAINTENANCE = 'MAINTENANCE', 'Maintenance'


# Track the loan from pending collection to closure or cancellation.
class LoanStatus(models.TextChoices):
    PENDING_COLLECTION = 'PENDING_COLLECTION', 'Pending collection'
    ACTIVE = 'ACTIVE', 'Active'
    AWAITING_RETURN_REVIEW = 'AWAITING_RETURN_REVIEW', 'Awaiting return review'
    CLOSED = 'CLOSED', 'Closed'
    CANCELLED = 'CANCELLED', 'Cancelled'


class ReviewOutcome(models.TextChoices):
    AVAILABLE = 'AVAILABLE', 'Available'
    MAINTENANCE = 'MAINTENANCE', 'Maintenance'


class InspectionType(models.TextChoices):
    COLLECTION = 'COLLECTION', 'Collection'
    RETURN = 'RETURN', 'Return'


class InspectionComponent(models.TextChoices):
    SCREEN_DISPLAY = 'SCREEN_DISPLAY', 'Screen / display'
    KEYBOARD_TOUCHPAD = 'KEYBOARD_TOUCHPAD', 'Keyboard / touchpad'
    BODY_HINGES = 'BODY_HINGES', 'Body / hinges'
    CHARGER_ACCESSORIES = 'CHARGER_ACCESSORIES', 'Charger / accessories'
    POWER_OPERATION = 'POWER_OPERATION', 'Power / operation'


class ItemCondition(models.TextChoices):
    GOOD = 'GOOD', 'Good'
    MINOR_DAMAGE = 'MINOR_DAMAGE', 'Minor damage'
    MAJOR_DAMAGE = 'MAJOR_DAMAGE', 'Major damage'
    MISSING = 'MISSING', 'Missing'
    NOT_FUNCTIONAL = 'NOT_FUNCTIONAL', 'Not functional'
    NOT_TESTED = 'NOT_TESTED', 'Not tested'


# Identify an inventory asset and track its lending availability.
class Laptop(models.Model):
    asset_tag = models.CharField(max_length=64, unique=True)
    serial_number = models.CharField(max_length=128, blank=True, null=True, unique=True)
    manufacturer = models.CharField(max_length=100)
    model = models.CharField(max_length=100)
    status = models.CharField(max_length=16, choices=LaptopStatus, default=LaptopStatus.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(asset_tag=''), name='laptop_asset_tag_required'),
            models.CheckConstraint(
                condition=models.Q(serial_number__isnull=True) | ~models.Q(serial_number=''),
                name='laptop_serial_null_or_nonempty',
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=LaptopStatus.values), name='laptop_valid_status',
            ),
        ]

    def __str__(self):
        return f'{self.asset_tag} ({self.manufacturer} {self.model})'


# Keep the borrower, asset and decisions for one loan. Protected
# references retain its history, and only unfinished loans block reuse.
class Loan(models.Model):
    laptop = models.ForeignKey(Laptop, on_delete=models.PROTECT, related_name='loans')
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='borrowed_loans',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_loans',
    )
    status = models.CharField(
        max_length=24, choices=LoanStatus, default=LoanStatus.PENDING_COLLECTION,
    )
    expected_return_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    collected_at = models.DateTimeField(blank=True, null=True)
    returned_at = models.DateTimeField(blank=True, null=True)
    review_outcome = models.CharField(max_length=16, choices=ReviewOutcome, blank=True, null=True)
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='reviewed_loans',
        blank=True, null=True,
    )
    reviewed_at = models.DateTimeField(blank=True, null=True)
    closed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['laptop'],
                condition=models.Q(status__in=[
                    LoanStatus.PENDING_COLLECTION, LoanStatus.ACTIVE,
                    LoanStatus.AWAITING_RETURN_REVIEW,
                ]),
                name='loan_one_unfinished_per_laptop',
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=LoanStatus.values), name='loan_valid_status',
            ),
            models.CheckConstraint(
                condition=models.Q(review_outcome__isnull=True)
                | models.Q(review_outcome__in=ReviewOutcome.values),
                name='loan_valid_review_outcome',
            ),
        ]

    def __str__(self):
        return f'Loan {self.pk} ({self.laptop.asset_tag})'


# Keep a loan's collection or return snapshot with inspector and time.
class Inspection(models.Model):
    loan = models.ForeignKey(Loan, on_delete=models.PROTECT, related_name='inspections')
    inspected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='performed_inspections',
    )
    inspection_type = models.CharField(max_length=12, choices=InspectionType)
    inspected_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['loan', 'inspection_type'], name='inspection_one_per_loan_and_type',
            ),
            models.CheckConstraint(
                condition=models.Q(inspection_type__in=InspectionType.values),
                name='inspection_valid_type',
            ),
        ]

    def __str__(self):
        return f'{self.get_inspection_type_display()} inspection for loan {self.loan_id}'


# Keep one component's condition and observation within its snapshot.
#
# Uniqueness prevents duplicate components. Inspection validation requires
# all five tested components before a snapshot can support a transition.
class InspectionItem(models.Model):
    inspection = models.ForeignKey(Inspection, on_delete=models.PROTECT, related_name='items')
    component = models.CharField(max_length=24, choices=InspectionComponent)
    condition = models.CharField(max_length=16, choices=ItemCondition)
    observations = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['inspection', 'component'], name='item_one_component_per_inspection',
            ),
            models.CheckConstraint(
                condition=models.Q(component__in=InspectionComponent.values),
                name='item_valid_component',
            ),
            models.CheckConstraint(
                condition=models.Q(condition__in=ItemCondition.values),
                name='item_valid_condition',
            ),
        ]

    def __str__(self):
        return f'{self.get_component_display()} ({self.get_condition_display()})'
