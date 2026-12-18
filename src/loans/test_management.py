# Verify inventory changes, loan allocation and cancellation safeguards.

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from .models import InspectionType, Laptop, LaptopStatus, Loan, LoanStatus
from .permissions import STAFF_ROLE, STUDENT_ROLE
from .services import LoanOperationError, allocate_loan, cancel_loan


class ManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        student_group = Group.objects.create(name=STUDENT_ROLE)
        staff_group = Group.objects.create(name=STAFF_ROLE)
        cls.staff = users.create_user(username='phase4_staff')
        cls.student = users.create_user(username='phase4_student')
        cls.other = users.create_user(username='phase4_other')
        cls.inactive = users.create_user(username='phase4_inactive', is_active=False)
        cls.no_role = users.create_user(username='phase4_unassigned')
        cls.conflict = users.create_user(username='phase4_conflict')
        cls.staff.groups.add(staff_group)
        for user in (cls.student, cls.other, cls.inactive, cls.conflict):
            user.groups.add(student_group)
        cls.conflict.groups.add(staff_group)
        cls.laptop = Laptop.objects.create(
            asset_tag='P4-FIXTURE', serial_number='P4-SERIAL', manufacturer='Example', model='Training',
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.today = timezone.localdate()
        self.details = {
            'asset_tag': 'P4-NEW', 'serial_number': ' ', 'manufacturer': 'Example', 'model': 'New',
        }
        self.allocation = {
            'laptop': self.laptop.pk, 'student': self.student.pk, 'expected_return_date': self.today,
        }

    def allocate(self, **overrides):
        arguments = {
            'actor': self.staff, 'laptop_id': self.laptop.pk,
            'student_id': self.student.pk, 'expected_return_date': self.today,
        }
        return allocate_loan(**(arguments | overrides))

    def test_staff_registers_views_and_updates_laptop_without_editing_status(self):
        response = self.client.post(reverse('laptop_register'), self.details | {'status': 'MAINTENANCE'}, follow=True)
        self.assertContains(response, 'Laptop registered.')
        laptop = Laptop.objects.get(asset_tag='P4-NEW')
        self.assertEqual(laptop.status, LaptopStatus.AVAILABLE)
        self.assertIsNone(laptop.serial_number)
        detail = reverse('laptop_detail', args=[laptop.pk])
        self.assertContains(self.client.get(detail), 'Edit laptop')
        self.assertContains(self.client.get(detail), 'Available')

        loan = self.allocate(laptop_id=laptop.pk)
        response = self.client.post(
            reverse('laptop_update', args=[laptop.pk]),
            self.details | {'model': 'Updated', 'status': 'AVAILABLE'}, follow=True,
        )
        self.assertContains(response, 'Laptop details updated.')
        laptop.refresh_from_db()
        self.assertEqual(laptop.model, 'Updated')
        self.assertEqual(laptop.status, LaptopStatus.RESERVED)
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)

    def test_laptop_validation_rejects_duplicates_missing_whitespace_and_overlong_fields(self):
        cases = (
            ('asset_tag', self.laptop.asset_tag), ('serial_number', self.laptop.serial_number),
            ('asset_tag', '   '), ('manufacturer', ''), ('model', '   '),
            ('asset_tag', 'A' * 65), ('serial_number', 'S' * 129),
            ('manufacturer', 'M' * 101), ('model', 'M' * 101),
        )
        for field, value in cases:
            with self.subTest(field=field, value=value):
                response = self.client.post(reverse('laptop_register'), self.details | {field: value})
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['laptop_form'].errors)
        self.assertEqual(Laptop.objects.count(), 1)

    # Preserve the full saved row after a rejected registration.
    def test_rejected_duplicate_registration_preserves_updated_laptop(self):
        register = reverse('laptop_register')
        original = {
            'asset_tag': 'P4-MANUAL-001',
            'serial_number': '',
            'manufacturer': 'Example',
            'model': 'Training Laptop',
        }
        self.assertRedirects(self.client.post(register, original), reverse('dashboard'))
        stored_laptop = Laptop.objects.values().get(asset_tag=original['asset_tag'])
        update = reverse('laptop_update', args=[stored_laptop['id']])
        self.assertRedirects(
            self.client.post(update, original | {'model': 'Training Laptop A'}), reverse('dashboard'),
        )
        before = Laptop.objects.values().get(pk=stored_laptop['id'])
        self.assertEqual((before['manufacturer'], before['model']), ('Example', 'Training Laptop A'))

        response = self.client.post(register, original | {'manufacturer': 'HP', 'model': 'EliteBook'})
        self.assertContains(response, 'Laptop with this Asset tag already exists.')
        self.assertEqual(Laptop.objects.values().get(asset_tag=original['asset_tag']), before)

        inventory = self.client.get(reverse('dashboard'))
        self.assertContains(inventory, 'Example Training Laptop A')
        self.assertNotContains(inventory, 'HP EliteBook')

    def test_laptop_update_can_keep_existing_identifiers_and_rejects_unknown_record(self):
        data = self.details | {'asset_tag': self.laptop.asset_tag, 'serial_number': self.laptop.serial_number}
        self.assertRedirects(
            self.client.post(reverse('laptop_update', args=[self.laptop.pk]), data), reverse('dashboard'),
        )
        self.assertEqual(self.client.get(reverse('laptop_detail', args=[999])).status_code, 404)
        self.assertEqual(self.client.post(reverse('laptop_update', args=[999]), data).status_code, 404)
        self.assertEqual(Laptop.objects.count(), 1)

    def test_allocation_accepts_today_records_actor_ignores_tampering_and_rejects_repeat(self):
        url = reverse('loan_allocate')
        response = self.client.post(
            url, self.allocation | {'created_by': self.other.pk, 'status': 'CLOSED'}, follow=True,
        )
        self.assertContains(response, 'Loan allocated.')
        loan = Loan.objects.get()
        self.assertEqual((loan.created_by, loan.student, loan.laptop), (self.staff, self.student, self.laptop))
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)
        self.assertEqual(loan.expected_return_date, self.today)
        self.assertIsNotNone(loan.created_at)
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, LaptopStatus.RESERVED)
        response = self.client.post(url, self.allocation)
        self.assertIn('laptop', response.context['allocation_form'].errors)
        self.assertEqual(Loan.objects.count(), 1)

    def test_allocation_form_rejects_invalid_choices_and_dates(self):
        cases = (
            ('student', self.inactive.pk), ('student', self.no_role.pk), ('student', self.conflict.pk),
            ('student', self.staff.pk), ('student', 999), ('student', 'invalid'),
            ('laptop', 999), ('laptop', 'invalid'), ('expected_return_date', ''),
            ('expected_return_date', self.today - timedelta(days=1)),
        )
        for field, value in cases:
            with self.subTest(field=field, value=value):
                response = self.client.post(reverse('loan_allocate'), self.allocation | {field: value})
                self.assertIn(field, response.context['allocation_form'].errors)
        self.assertFalse(Loan.objects.exists())

    def test_service_revalidates_student_date_and_laptop_without_form(self):
        cases = (
            {'student_id': self.inactive.pk}, {'student_id': self.conflict.pk},
            {'student_id': self.no_role.pk}, {'student_id': 999}, {'laptop_id': 999},
            {'expected_return_date': self.today - timedelta(days=1)},
        )
        for overrides in cases:
            with self.subTest(**overrides), self.assertRaises(LoanOperationError):
                self.allocate(**overrides)
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, LaptopStatus.AVAILABLE)
        self.assertFalse(Loan.objects.exists())

    def test_unavailable_and_inconsistently_available_laptops_are_rejected(self):
        Laptop.objects.filter(pk=self.laptop.pk).update(status=LaptopStatus.MAINTENANCE)
        response = self.client.post(reverse('loan_allocate'), self.allocation)
        self.assertIn('laptop', response.context['allocation_form'].errors)
        with self.assertRaises(LoanOperationError):
            self.allocate()
        Laptop.objects.filter(pk=self.laptop.pk).update(status=LaptopStatus.AVAILABLE)
        Loan.objects.create(
            laptop=self.laptop, student=self.student, created_by=self.staff, expected_return_date=self.today,
        )
        response = self.client.post(reverse('loan_allocate'), self.allocation)
        self.assertIn('laptop', response.context['allocation_form'].errors)
        with self.assertRaises(LoanOperationError):
            self.allocate()
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, LaptopStatus.AVAILABLE)
        self.assertEqual(Loan.objects.count(), 1)

    # Undo the earlier laptop reservation when the loan insert fails.
    def test_failed_loan_insert_rolls_back_laptop_claim(self):
        for error in (IntegrityError, OperationalError):
            with self.subTest(error=error), patch('loans.services.Loan.objects.create', side_effect=error):
                with self.assertRaises(LoanOperationError):
                    self.allocate()
            self.laptop.refresh_from_db()
            self.assertEqual(self.laptop.status, LaptopStatus.AVAILABLE)
            self.assertFalse(Loan.objects.exists())

    def test_staff_cancels_pending_loan_once_and_preserves_history(self):
        loan = self.allocate()
        url = reverse('loan_cancel', args=[loan.pk])
        self.assertContains(self.client.get(reverse('dashboard')), 'Cancel loan')
        self.assertContains(self.client.post(url, follow=True), 'Loan cancelled.')
        loan.refresh_from_db()
        self.laptop.refresh_from_db()
        self.assertEqual(loan.status, LoanStatus.CANCELLED)
        self.assertIsNotNone(loan.closed_at)
        self.assertEqual(self.laptop.status, LaptopStatus.AVAILABLE)
        self.assertContains(self.client.post(url, follow=True), 'Only an eligible pending collection loan')
        original_closed_at = loan.closed_at
        loan.refresh_from_db()
        self.assertEqual(loan.closed_at, original_closed_at)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse('loan_detail', args=[loan.pk])), 'Cancelled')

    def test_cancellation_rejects_invalid_states_inspections_and_unknown_ids(self):
        loan = self.allocate()
        for status in (LoanStatus.ACTIVE, LoanStatus.CLOSED, LoanStatus.AWAITING_RETURN_REVIEW):
            Loan.objects.filter(pk=loan.pk).update(status=status)
            with self.subTest(status=status), self.assertRaises(LoanOperationError):
                cancel_loan(actor=self.staff, loan_id=loan.pk)
        Loan.objects.filter(pk=loan.pk).update(status=LoanStatus.PENDING_COLLECTION)
        Laptop.objects.filter(pk=self.laptop.pk).update(status=LaptopStatus.AVAILABLE)
        with self.assertRaises(LoanOperationError):
            cancel_loan(actor=self.staff, loan_id=loan.pk)
        Laptop.objects.filter(pk=self.laptop.pk).update(status=LaptopStatus.RESERVED)
        loan.inspections.create(inspected_by=self.student, inspection_type=InspectionType.COLLECTION)
        with self.assertRaises(LoanOperationError):
            cancel_loan(actor=self.staff, loan_id=loan.pk)
        response = self.client.post(reverse('loan_cancel', args=[999]), follow=True)
        self.assertContains(response, 'Only an eligible pending collection loan')
        loan.refresh_from_db()
        self.laptop.refresh_from_db()
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)
        self.assertIsNone(loan.closed_at)
        self.assertEqual(self.laptop.status, LaptopStatus.RESERVED)

    # Keep the loan pending and asset reserved after a failed release.
    def test_failed_laptop_release_rolls_back_cancellation(self):
        loan = self.allocate()
        with patch('loans.services.Laptop.objects.filter', side_effect=OperationalError):
            with self.assertRaises(LoanOperationError):
                cancel_loan(actor=self.staff, loan_id=loan.pk)
        loan.refresh_from_db()
        self.laptop.refresh_from_db()
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)
        self.assertIsNone(loan.closed_at)
        self.assertEqual(self.laptop.status, LaptopStatus.RESERVED)

    def test_student_sees_only_own_loans_and_direct_access_is_scoped(self):
        own = self.allocate()
        other_laptop = Laptop.objects.create(asset_tag='P4-PRIVATE', manufacturer='Example', model='Other')
        other = self.allocate(laptop_id=other_laptop.pk, student_id=self.other.pk)
        self.assertContains(self.client.get(reverse('dashboard')), 'P4-PRIVATE')
        self.assertContains(self.client.get(reverse('loan_detail', args=[other.pk])), 'P4-PRIVATE')
        self.client.force_login(self.student)
        response = self.client.get(reverse('dashboard'), {'student': self.other.pk, 'loan_id': other.pk})
        self.assertContains(response, 'P4-FIXTURE')
        self.assertNotContains(response, 'P4-PRIVATE')
        self.assertNotContains(response, 'Register laptop')
        self.assertNotContains(response, 'Allocate laptop')
        self.assertNotContains(response, 'Cancel loan')
        self.assertContains(self.client.get(reverse('loan_detail', args=[own.pk])), 'P4-FIXTURE')
        response = self.client.get(reverse('loan_detail', args=[other.pk]))
        self.assertNotContains(response, 'P4-PRIVATE', status_code=404)
        self.assertEqual(self.client.get(reverse('laptop_detail', args=[self.laptop.pk])).status_code, 403)

    # Reject disallowed actors, methods and missing CSRF tokens.
    def test_protected_operations_require_staff_csrf_and_post(self):
        loan = self.allocate()
        endpoints = (
            (reverse('laptop_register'), self.details),
            (reverse('laptop_update', args=[self.laptop.pk]), self.details),
            (reverse('loan_allocate'), self.allocation),
            (reverse('loan_cancel', args=[loan.pk]), {}),
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        for url, data in endpoints:
            with self.subTest(url=url):
                self.client.force_login(self.staff)
                self.assertEqual(self.client.get(url).status_code, 405)
                self.assertEqual(csrf_client.post(url, data).status_code, 403)
                for user in (self.student, self.no_role, self.conflict):
                    self.client.force_login(user)
                    self.assertContains(self.client.post(url, data), 'Access Denied', status_code=403)
                self.client.logout()
                self.assertRedirects(self.client.post(url, data), f'{reverse("login")}?next={url}')
        self.assertEqual(Laptop.objects.count(), 1)
        self.assertEqual(Loan.objects.count(), 1)
        loan.refresh_from_db()
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)
        with self.assertRaises(PermissionDenied):
            self.allocate(actor=self.student)
        with self.assertRaises(PermissionDenied):
            cancel_loan(actor=self.student, loan_id=loan.pk)


# Exercise competing reservations across independent connections.
class ConcurrentAllocationTests(TransactionTestCase):
    def test_competing_requests_leave_one_loan_and_one_reserved_laptop(self):
        users = get_user_model().objects
        staff = users.create_user(username='concurrent_staff')
        staff.groups.add(Group.objects.create(name=STAFF_ROLE))
        student = users.create_user(username='concurrent_student')
        student.groups.add(Group.objects.create(name=STUDENT_ROLE))
        laptop = Laptop.objects.create(asset_tag='P4-RACE', manufacturer='Example', model='Training')
        ready = Barrier(2, timeout=5)

        def compete():
            try:
                actor = users.get(pk=staff.pk)
                ready.wait()
                return allocate_loan(
                    actor=actor, laptop_id=laptop.pk, student_id=student.pk,
                    expected_return_date=timezone.localdate(),
                ).pk
            except LoanOperationError:
                return None
            finally:
                connections.close_all()

        # Run both requests against the same asset before checking storage.
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(compete)
            second = executor.submit(compete)
            outcomes = (first.result(), second.result())

        loan = Loan.objects.get()
        self.assertCountEqual(outcomes, (loan.pk, None))
        self.assertEqual(loan.status, LoanStatus.PENDING_COLLECTION)
        laptop.refresh_from_db()
        self.assertEqual(laptop.status, LaptopStatus.RESERVED)
