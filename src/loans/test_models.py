# Verify the schema constraints independently of dashboard services.

from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.forms import modelform_factory
from django.test import TestCase

from .models import (
    Inspection, InspectionComponent, InspectionItem, InspectionType, ItemCondition,
    Laptop, LaptopStatus, Loan, LoanStatus,
)


class DomainModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.student = users.create_user(username='fixture_student')
        cls.operator = users.create_user(username='fixture_operator')
        cls.reviewer = users.create_user(username='fixture_reviewer')
        cls.laptop = Laptop.objects.create(
            asset_tag='TEST-001', serial_number='SERIAL-001', manufacturer='Example', model='One',
        )
        cls.loan = Loan.objects.create(
            laptop=cls.laptop, student=cls.student, created_by=cls.operator,
            expected_return_date=date(2099, 1, 15), reviewed_by=cls.reviewer,
        )
        cls.collection = cls.loan.inspections.create(
            inspected_by=cls.student, inspection_type=InspectionType.COLLECTION,
        )
        cls.item = cls.collection.items.create(
            component=InspectionComponent.SCREEN_DISPLAY, condition=ItemCondition.GOOD,
        )

    def create_loan(self, status=LoanStatus.PENDING_COLLECTION):
        return Loan.objects.create(
            laptop=self.laptop, student=self.student, created_by=self.operator,
            expected_return_date=self.loan.expected_return_date, status=status,
        )

    def test_persists_defaults_and_relationships(self):
        laptop = Laptop.objects.get(asset_tag='TEST-001')
        loan = laptop.loans.get()
        inspection = loan.inspections.get()
        item = inspection.items.get()

        self.assertEqual(laptop.status, LaptopStatus.AVAILABLE)
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)
        self.assertEqual(loan.student, self.student)
        self.assertEqual(loan.created_by, self.operator)
        self.assertIsNone(loan.review_outcome)
        self.assertEqual(inspection.inspected_by, self.student)
        self.assertEqual(inspection.inspection_type, InspectionType.COLLECTION)
        self.assertEqual(item, self.item)
        self.assertEqual(item.condition, ItemCondition.GOOD)
        self.assertIsNotNone(inspection.inspected_at)

    def test_asset_tag_is_required_and_unique_at_database(self):
        for tag in ('', self.laptop.asset_tag):
            with self.subTest(tag=tag), self.assertRaises(IntegrityError), transaction.atomic():
                Laptop.objects.create(asset_tag=tag, manufacturer='Example', model='Two')

    def test_serial_uniqueness_allows_multiple_blank_form_serials(self):
        form_class = modelform_factory(
            Laptop, fields=('asset_tag', 'serial_number', 'manufacturer', 'model'),
        )
        for tag in ('TEST-002', 'TEST-003'):
            form = form_class(data={
                'asset_tag': tag, 'serial_number': '', 'manufacturer': 'Example', 'model': 'Two',
            })
            self.assertTrue(form.is_valid(), form.errors)
            self.assertIsNone(form.save().serial_number)
        self.assertEqual(Laptop.objects.filter(serial_number__isnull=True).count(), 2)
        for serial in ('', self.laptop.serial_number):
            with self.subTest(serial=serial), self.assertRaises(IntegrityError), transaction.atomic():
                Laptop.objects.create(
                    asset_tag='TEST-004', serial_number=serial, manufacturer='Example', model='Two',
                )

    # Check partial uniqueness for every unfinished loan state.
    def test_each_unfinished_status_blocks_a_second_unfinished_loan(self):
        for status in (LoanStatus.PENDING_COLLECTION, LoanStatus.ACTIVE,
                       LoanStatus.AWAITING_RETURN_REVIEW):
            Loan.objects.filter(pk=self.loan.pk).update(status=status)
            with self.subTest(status=status), self.assertRaises(IntegrityError), transaction.atomic():
                self.create_loan()

    def test_terminal_loans_allow_a_new_unfinished_loan(self):
        Loan.objects.filter(pk=self.loan.pk).update(status=LoanStatus.CLOSED)
        self.create_loan(LoanStatus.CANCELLED)
        self.assertEqual(self.create_loan().status, LoanStatus.PENDING_COLLECTION)
        self.assertEqual(self.laptop.loans.count(), 3)

    def test_database_allows_only_one_collection_and_one_return_inspection(self):
        self.loan.inspections.create(inspected_by=self.operator, inspection_type=InspectionType.RETURN)
        for kind in InspectionType:
            with self.subTest(kind=kind), self.assertRaises(IntegrityError), transaction.atomic():
                self.loan.inspections.create(inspected_by=self.operator, inspection_type=kind)
        self.assertEqual(self.loan.inspections.count(), 2)

    def test_components_are_unique_per_inspection(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.collection.items.create(
                component=self.item.component, condition=ItemCondition.MINOR_DAMAGE,
            )
        returned = self.loan.inspections.create(
            inspected_by=self.operator, inspection_type=InspectionType.RETURN,
        )
        item = returned.items.create(component=self.item.component, condition=ItemCondition.GOOD)
        self.assertNotEqual(item.inspection_id, self.item.inspection_id)

    def test_invalid_choices_fail_model_validation_and_database_update(self):
        cases = [
            (self.laptop, 'status'), (self.loan, 'status'), (self.loan, 'review_outcome'),
            (self.collection, 'inspection_type'), (self.item, 'component'), (self.item, 'condition'),
        ]
        for obj, field in cases:
            with self.subTest(model=type(obj).__name__, field=field):
                original = getattr(obj, field)
                setattr(obj, field, 'INVALID')
                with self.assertRaises(ValidationError) as error:
                    obj.full_clean()
                self.assertEqual(error.exception.error_dict[field][0].code, 'invalid_choice')
                setattr(obj, field, original)
                with self.assertRaises(IntegrityError), transaction.atomic():
                    type(obj).objects.filter(pk=obj.pk).update(**{field: 'INVALID'})

    # Preserve referenced assets, people and inspection history.
    def test_referenced_records_are_protected_from_deletion(self):
        for obj in (self.laptop, self.loan, self.collection, self.student, self.operator, self.reviewer):
            with self.subTest(model=type(obj).__name__), self.assertRaises(ProtectedError):
                obj.delete()
