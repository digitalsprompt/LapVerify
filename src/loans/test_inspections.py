# Verify inspection integrity, review decisions and clearance behaviour.

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, OperationalError, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .inspections import InspectionDataError, compare_conditions
from .models import (
    Inspection, InspectionComponent, InspectionItem, InspectionType, ItemCondition, Laptop, LaptopStatus,
    LoanStatus, ReviewOutcome,
)
from .permissions import STAFF_ROLE, STUDENT_ROLE
from .services import LoanOperationError, allocate_loan, clear_maintenance, review_return, submit_collection, submit_return


def checklist(**conditions):
    return [
        InspectionItem(component=component, condition=conditions.get(component, ItemCondition.GOOD))
        for component in InspectionComponent.values
    ]


class InspectionLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        students = Group.objects.create(name=STUDENT_ROLE)
        staff_group = Group.objects.create(name=STAFF_ROLE)
        cls.owner = users.create_user(username='p5_student')
        cls.other = users.create_user(username='p5_other')
        cls.staff = users.create_user(username='p5_staff')
        cls.no_role = users.create_user(username='p5_unassigned')
        cls.conflicting = users.create_user(username='p5_conflict')
        cls.inactive = users.create_user(username='p5_inactive', is_active=False)
        for student in (cls.owner, cls.other, cls.conflicting, cls.inactive):
            student.groups.add(students)
        cls.staff.groups.add(staff_group)
        cls.conflicting.groups.add(staff_group)
        cls.laptop = Laptop.objects.create(asset_tag='P5-FIXTURE', manufacturer='Example', model='Training')
        cls.loan = allocate_loan(
            actor=cls.staff, laptop_id=cls.laptop.pk, student_id=cls.owner.pk,
            expected_return_date=timezone.localdate(),
        )

    def route(self, name):
        return reverse(name, args=[self.loan.pk])

    def payload(self, **conditions):
        return {f'condition_{item.component}': item.condition for item in checklist(**conditions)}

    def collect(self, items=None):
        return submit_collection(
            actor=self.owner, loan_id=self.loan.pk, items=checklist() if items is None else items,
        )

    def return_laptop(self, items=None):
        return submit_return(
            actor=self.staff, loan_id=self.loan.pk, items=checklist() if items is None else items,
        )

    def review(self, outcome=ReviewOutcome.AVAILABLE, notes=''):
        return review_return(actor=self.staff, loan_id=self.loan.pk, outcome=outcome, notes=notes)

    def assert_status(self, loan_status, laptop_status):
        self.loan.refresh_from_db()
        self.laptop.refresh_from_db()
        self.assertEqual((self.loan.status, self.laptop.status), (loan_status, laptop_status))

    def test_owner_collection_stores_complete_checklist_and_cannot_be_overwritten(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        detail = self.route('loan_detail')
        collection_url = self.route('loan_collect')
        response = browser.get(detail)
        self.assertContains(response, 'Submit collection inspection')
        self.assertNotContains(response, ItemCondition.NOT_TESTED)
        token = browser.cookies['csrftoken'].value
        data = self.payload(BODY_HINGES=ItemCondition.MINOR_DAMAGE) | {
            'notes': 'Collection notes', 'observations_BODY_HINGES': 'Existing scratch',
        }
        self.assertRedirects(browser.post(collection_url, data, headers={'X-CSRFToken': token}), detail)
        self.assert_status(LoanStatus.ACTIVE, LaptopStatus.ON_LOAN)
        self.assertIsNotNone(self.loan.collected_at)
        inspection = self.loan.inspections.get()
        self.assertEqual((inspection.inspection_type, inspection.inspected_by), (InspectionType.COLLECTION, self.owner))
        self.assertEqual(inspection.notes, 'Collection notes')
        self.assertSetEqual(set(inspection.items.values_list('component', flat=True)), set(InspectionComponent.values))
        self.assertEqual(inspection.items.count(), 5)
        body = inspection.items.get(component=InspectionComponent.BODY_HINGES)
        self.assertEqual((body.condition, body.observations), (ItemCondition.MINOR_DAMAGE, 'Existing scratch'))
        response = browser.get(detail)
        self.assertContains(response, 'Existing scratch')
        self.assertNotContains(response, 'Submit collection inspection')
        self.assertNotContains(response, 'Submit return inspection')

        retry = browser.post(collection_url, self.payload(), follow=True, headers={'X-CSRFToken': token})
        self.assertContains(retry, 'no longer eligible for collection')
        self.assertEqual(self.loan.inspections.count(), 1)
        body.refresh_from_db()
        self.assertEqual((body.condition, body.observations), (ItemCondition.MINOR_DAMAGE, 'Existing scratch'))

    def test_checklist_form_rejects_incomplete_duplicate_invalid_and_forged_fields(self):
        self.client.force_login(self.owner)
        payload = self.payload()
        incomplete = payload.copy()
        del incomplete['condition_POWER_OPERATION']
        cases = (
            (incomplete, 'This field is required.'),
            (payload | {'condition_BODY_HINGES': [ItemCondition.GOOD, ItemCondition.MISSING]}, 'only once'),
            (payload | {'condition_BODY_HINGES': 'BOGUS'}, 'Select a valid choice.'),
            (payload | {'condition_BODY_HINGES': ItemCondition.NOT_TESTED}, 'Select a valid choice.'),
            (payload | {'condition_BATTERY': ItemCondition.GOOD}, 'unexpected fields'),
            (payload | {'attachment': SimpleUploadedFile('test.txt', b'test')}, 'unexpected fields'),
            (payload | {'inspected_by': self.staff.pk, 'inspection_type': 'RETURN', 'status': 'CLOSED'}, 'unexpected fields'),
        )
        for data, error in cases:
            with self.subTest(data=data):
                self.assertContains(self.client.post(self.route('loan_collect'), data), error)
        self.assertFalse(Inspection.objects.exists())
        self.assert_status(LoanStatus.PENDING_COLLECTION, LaptopStatus.RESERVED)

    def test_collection_service_validates_checklist_ownership_and_lifecycle(self):
        items = checklist()
        bad = (
            items[:-1], items + [items[0]], checklist(BODY_HINGES='BOGUS'),
            checklist(BODY_HINGES=ItemCondition.NOT_TESTED),
        )
        for invalid in bad:
            with self.assertRaises(LoanOperationError):
                self.collect(invalid)
        for actor in (self.other, self.staff, self.inactive, self.conflicting):
            with self.subTest(actor=actor), self.assertRaises(PermissionDenied):
                submit_collection(actor=actor, loan_id=self.loan.pk, items=items)
        for model, key, fields in (
            (type(self.laptop), self.laptop.pk, {'status': LaptopStatus.AVAILABLE}),
            (type(self.loan), self.loan.pk, {'status': LoanStatus.CANCELLED}),
            (type(self.loan), self.loan.pk, {'returned_at': timezone.now()}),
        ):
            with self.subTest(fields=fields):
                record = model.objects.get(pk=key)
                model.objects.filter(pk=key).update(**fields)
                with self.assertRaises(LoanOperationError):
                    self.collect()
                model.objects.filter(pk=key).update(**{field: getattr(record, field) for field in fields})
        legacy = self.loan.inspections.create(inspected_by=self.staff, inspection_type=InspectionType.RETURN)
        with self.assertRaises(LoanOperationError):
            self.collect()
        self.assertEqual(list(self.loan.inspections.all()), [legacy])
        self.assert_status(LoanStatus.PENDING_COLLECTION, LaptopStatus.RESERVED)

    # Undo the transition, snapshot and items after a partial write.
    def test_inspection_item_write_failure_rolls_back_collection_and_return(self):
        real_bulk_create = InspectionItem.objects.bulk_create

        def fail_after_insert(records):
            # Insert real rows so rollback is tested after data has changed.
            real_bulk_create(records)
            raise IntegrityError('simulated later write failure')

        with patch('loans.services.InspectionItem.objects.bulk_create', side_effect=fail_after_insert):
            with self.assertRaises(LoanOperationError):
                self.collect()
        self.assertFalse(Inspection.objects.exists())
        self.assertFalse(InspectionItem.objects.exists())
        self.assert_status(LoanStatus.PENDING_COLLECTION, LaptopStatus.RESERVED)
        self.assertIsNone(self.loan.collected_at)

        collection = self.collect()
        with patch('loans.services.InspectionItem.objects.bulk_create', side_effect=fail_after_insert):
            with self.assertRaises(LoanOperationError):
                self.return_laptop()
        self.assertEqual(list(self.loan.inspections.all()), [collection])
        self.assertEqual(InspectionItem.objects.count(), 5)
        self.assert_status(LoanStatus.ACTIVE, LaptopStatus.ON_LOAN)
        self.assertIsNone(self.loan.returned_at)

    def test_staff_return_preserves_collection_and_waits_for_review(self):
        collection = self.collect()
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(self.route('loan_detail')), 'Submit return inspection')
        invalid = self.payload(POWER_OPERATION=ItemCondition.NOT_TESTED)
        self.assertContains(self.client.post(self.route('loan_return'), invalid), 'Select a valid choice.')
        response = self.client.post(
            self.route('loan_return'), self.payload() | {'notes': 'Returned with case'}, follow=True,
        )
        self.assertContains(response, 'Return inspection recorded.')
        self.assertContains(response, 'Final return review')
        self.assertContains(response, '0 changed')
        self.assert_status(LoanStatus.AWAITING_RETURN_REVIEW, LaptopStatus.UNDER_REVIEW)
        self.assertIsNotNone(self.loan.returned_at)
        self.assertIsNone(self.loan.closed_at)
        returned = self.loan.inspections.get(inspection_type=InspectionType.RETURN)
        self.assertEqual(returned.inspected_by, self.staff)
        self.assertEqual(returned.notes, 'Returned with case')
        self.assertEqual(returned.items.count(), 5)
        with self.assertRaises(LoanOperationError):
            self.return_laptop()
        self.assertEqual(self.loan.inspections.count(), 2)
        self.assertEqual(collection.items.count(), 5)

    def test_return_requires_complete_collection_and_consistent_state(self):
        with self.assertRaises(LoanOperationError):
            self.return_laptop()
        collection = self.collect()
        Laptop.objects.filter(pk=self.laptop.pk).update(status=LaptopStatus.RESERVED)
        with self.assertRaises(LoanOperationError):
            self.return_laptop()
        Laptop.objects.filter(pk=self.laptop.pk).update(status=LaptopStatus.ON_LOAN)
        collection.items.filter(component=InspectionComponent.POWER_OPERATION).delete()
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get(self.route('loan_detail')), 'Submit return inspection')
        with self.assertRaises(LoanOperationError):
            self.return_laptop()
        self.assert_status(LoanStatus.ACTIVE, LaptopStatus.ON_LOAN)
        self.assertIsNone(self.loan.returned_at)
        self.assertEqual(self.loan.inspections.count(), 1)

    # Keep matching stable when item order and wording differ.
    def test_comparison_matches_components_and_distinguishes_text_from_condition(self):
        before = checklist(BODY_HINGES=ItemCondition.MINOR_DAMAGE)
        collection = self.collect(before)
        unchanged = checklist(BODY_HINGES=ItemCondition.MINOR_DAMAGE)
        unchanged[-1].observations = 'Powered on during return'
        return_in_reverse_order = self.return_laptop(reversed(unchanged))
        comparison = compare_conditions(self.loan, collection, return_in_reverse_order)
        self.assertEqual((comparison.changed_count, comparison.unchanged_count), (0, 5))
        self.assertEqual(
            [row.collection.component for row in comparison.components], InspectionComponent.values,
        )
        self.assertEqual(
            [row.returned.component for row in comparison.components], InspectionComponent.values,
        )
        self.assertTrue(comparison.components[-1].observations_changed)
        self.assertFalse(comparison.components[-1].changed)
        self.client.force_login(self.owner)
        response = self.client.get(self.route('loan_detail'))
        self.assertContains(response, 'Observations differ')
        self.assertContains(response, 'Powered on during return')
        self.assertNotContains(response, 'Complete review and close loan')
        self.assertEqual(self.review().review_outcome, ReviewOutcome.AVAILABLE)

    def test_comparison_counts_one_and_then_two_changes_with_existing_damage(self):
        collection = self.collect(checklist(BODY_HINGES=ItemCondition.MINOR_DAMAGE))
        returned = self.return_laptop(checklist(
            BODY_HINGES=ItemCondition.MINOR_DAMAGE, CHARGER_ACCESSORIES=ItemCondition.MISSING,
        ))
        changed = [row.collection.component for row in compare_conditions(self.loan, collection, returned).components if row.changed]
        self.assertEqual(changed, [InspectionComponent.CHARGER_ACCESSORIES])
        # Simulate a different stored return snapshot for the comparison unit.
        returned.items.filter(component=InspectionComponent.BODY_HINGES).update(condition=ItemCondition.MAJOR_DAMAGE)
        comparison = compare_conditions(self.loan, collection, returned)
        self.assertEqual((comparison.changed_count, comparison.unchanged_count), (2, 3))
        changed = [row.collection.component for row in comparison.components if row.changed]
        self.assertEqual(changed, [InspectionComponent.BODY_HINGES, InspectionComponent.CHARGER_ACCESSORIES])
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(self.route('loan_detail')), '2 changed')

    def test_comparison_and_review_reject_incomplete_mismatched_or_untested_data(self):
        collection = self.collect()
        with self.assertRaises(LoanOperationError):
            self.review()
        returned = self.return_laptop()
        other_laptop = Laptop.objects.create(asset_tag='P5-OTHER', manufacturer='Example', model='Training')
        other = allocate_loan(
            actor=self.staff, laptop_id=other_laptop.pk, student_id=self.other.pk,
            expected_return_date=timezone.localdate(),
        )
        self.assertRaises(InspectionDataError, compare_conditions, other, collection, returned)
        self.assertRaises(InspectionDataError, compare_conditions, self.loan, returned, collection)
        self.assertRaises(InspectionDataError, compare_conditions, self.loan, collection, None)
        collection.items.filter(component=InspectionComponent.POWER_OPERATION).update(condition=ItemCondition.NOT_TESTED)
        self.assertRaises(InspectionDataError, compare_conditions, self.loan, collection, returned)
        with self.assertRaises(LoanOperationError):
            self.review()
        self.assert_status(LoanStatus.AWAITING_RETURN_REVIEW, LaptopStatus.UNDER_REVIEW)
        self.assertIsNone(self.loan.reviewed_at)
        self.client.force_login(self.staff)
        response = self.client.get(self.route('loan_detail'))
        self.assertContains(response, 'Comparison is unavailable')
        self.assertNotContains(response, 'Complete review and close loan')

    def test_staff_review_closes_unchanged_loan_and_releases_laptop(self):
        self.collect()
        self.return_laptop()
        self.client.force_login(self.staff)
        response = self.client.post(self.route('loan_review'), {'outcome': ReviewOutcome.AVAILABLE}, follow=True)
        self.assertContains(response, 'Final review recorded. Loan closed.')
        self.assert_status(LoanStatus.CLOSED, LaptopStatus.AVAILABLE)
        self.assertEqual((self.loan.review_outcome, self.loan.reviewed_by), (ReviewOutcome.AVAILABLE, self.staff))
        self.assertIsNotNone(self.loan.reviewed_at)
        self.assertEqual(self.loan.reviewed_at, self.loan.closed_at)
        self.assertGreaterEqual(self.loan.reviewed_at, self.loan.returned_at)
        reviewed_at = self.loan.reviewed_at
        with self.assertRaises(LoanOperationError):
            self.review(ReviewOutcome.MAINTENANCE, 'Attempt to replace review')
        self.loan.refresh_from_db()
        self.assertEqual((self.loan.reviewed_at, self.loan.review_outcome), (reviewed_at, ReviewOutcome.AVAILABLE))

    def test_changed_conditions_require_notes_and_maintenance_clearance_preserves_history(self):
        self.collect()
        self.return_laptop(checklist(CHARGER_ACCESSORIES=ItemCondition.MISSING))
        self.client.force_login(self.staff)
        response = self.client.post(
            self.route('loan_review'), {'outcome': ReviewOutcome.AVAILABLE, 'notes': ' . '},
        )
        self.assertContains(response, 'Enter review notes explaining')
        self.assert_status(LoanStatus.AWAITING_RETURN_REVIEW, LaptopStatus.UNDER_REVIEW)
        loan = self.review(ReviewOutcome.MAINTENANCE, 'Replace charger before reissue.')
        self.assertEqual(loan.review_notes, 'Replace charger before reissue.')
        self.assert_status(LoanStatus.CLOSED, LaptopStatus.MAINTENANCE)
        original_loan = type(loan).objects.values().get(pk=loan.pk)
        records = list(loan.inspections.order_by('pk').values())
        items = list(InspectionItem.objects.order_by('pk').values())
        detail = reverse('laptop_detail', args=[self.laptop.pk])
        clearance = reverse('laptop_clear_maintenance', args=[self.laptop.pk])
        response = self.client.get(detail)
        self.assertContains(response, 'Clear maintenance')
        confirmation = response.context['clearance_form'].initial | {'confirmed': 'on'}
        self.assertRedirects(self.client.post(clearance, confirmation), detail)
        self.assert_status(LoanStatus.CLOSED, LaptopStatus.AVAILABLE)
        self.assertNotContains(self.client.get(detail), 'Clear maintenance')
        self.assertEqual(type(loan).objects.values().get(pk=loan.pk), original_loan)
        self.assertEqual(list(loan.inspections.order_by('pk').values()), records)
        self.assertEqual(list(InspectionItem.objects.order_by('pk').values()), items)
        self.client.force_login(self.owner)
        history = self.client.get(self.route('loan_detail'))
        self.assertContains(history, 'Replace charger before reissue.')
        self.assertContains(history, 'Maintenance')

    # Keep invalid or failed reviews from committing a closure.
    def test_review_rejects_unknown_outcomes_requires_maintenance_notes_and_rolls_back(self):
        self.collect()
        self.return_laptop()
        for outcome, notes in (('CANCELLED', ''), (ReviewOutcome.MAINTENANCE, '   ')):
            with self.subTest(outcome=outcome), self.assertRaises(LoanOperationError):
                self.review(outcome, notes)
        with patch('loans.services.Laptop.objects.filter', side_effect=OperationalError('database is locked')):
            with self.assertRaises(LoanOperationError):
                self.review()
        self.assert_status(LoanStatus.AWAITING_RETURN_REVIEW, LaptopStatus.UNDER_REVIEW)
        self.assertIsNone(self.loan.review_outcome)
        self.assertIsNone(self.loan.reviewed_by)
        self.assertIsNone(self.loan.closed_at)
        self.assertIsNone(self.loan.reviewed_at)
        self.assertEqual(self.loan.inspections.count(), 2)

    def test_clearance_requires_maintenance_no_unfinished_loan_and_confirmation(self):
        for status in (LaptopStatus.RESERVED, LaptopStatus.AVAILABLE, LaptopStatus.UNDER_REVIEW, LaptopStatus.MAINTENANCE):
            Laptop.objects.filter(pk=self.laptop.pk).update(status=status)
            with self.subTest(status=status), self.assertRaises(LoanOperationError):
                clear_maintenance(
                    actor=self.staff, laptop_id=self.laptop.pk, confirmed=True,
                    expected_updated_at=self.laptop.updated_at,
                )
            self.laptop.refresh_from_db()
            self.assertEqual(self.laptop.status, status)
        unused = Laptop.objects.create(
            asset_tag='P5-MAINT', manufacturer='Example', model='Training', status=LaptopStatus.MAINTENANCE,
        )
        with self.assertRaises(LoanOperationError):
            clear_maintenance(
                actor=self.staff, laptop_id=unused.pk, confirmed=False, expected_updated_at=unused.updated_at,
            )
        unused.refresh_from_db()
        self.assertEqual(unused.status, LaptopStatus.MAINTENANCE)

    # Reject the raw checkbox value that previously passed coercion.
    def test_clearance_rejects_a_nonaffirmative_checkbox_value(self):
        self.collect()
        self.return_laptop()
        self.review(ReviewOutcome.MAINTENANCE, 'Inspect before reissue.')
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.staff)
        form = browser.get(reverse('laptop_detail', args=[self.laptop.pk])).context['clearance_form']
        token = browser.cookies['csrftoken'].value
        clearance = reverse('laptop_clear_maintenance', args=[self.laptop.pk])

        confirmation = form.initial | {'confirmed': 'no'}
        response = browser.post(clearance, confirmation, headers={'X-CSRFToken': token}, follow=True)

        self.assert_status(LoanStatus.CLOSED, LaptopStatus.MAINTENANCE)
        self.assertContains(response, 'Confirm that the laptop is suitable for reuse.')
        self.assertEqual(self.loan.review_outcome, ReviewOutcome.MAINTENANCE)

    # Reject an earlier form after a new loan ends in Maintenance.
    def test_stale_clearance_cannot_release_a_later_maintenance_decision(self):
        self.collect()
        self.return_laptop()
        self.review(ReviewOutcome.MAINTENANCE, 'First maintenance decision.')
        self.client.force_login(self.staff)
        detail = reverse('laptop_detail', args=[self.laptop.pk])
        clearance = reverse('laptop_clear_maintenance', args=[self.laptop.pk])
        first_form = self.client.get(detail).context['clearance_form'].initial | {'confirmed': 'on'}
        self.assertContains(self.client.post(clearance, first_form, follow=True), 'Maintenance cleared.')

        # Arrange a second decision with the same status and a newer version.
        second_loan = allocate_loan(
            actor=self.staff, laptop_id=self.laptop.pk, student_id=self.owner.pk,
            expected_return_date=timezone.localdate(),
        )
        submit_collection(actor=self.owner, loan_id=second_loan.pk, items=checklist())
        submit_return(actor=self.staff, loan_id=second_loan.pk, items=checklist())
        review_return(
            actor=self.staff, loan_id=second_loan.pk,
            outcome=ReviewOutcome.MAINTENANCE, notes='New maintenance decision.',
        )

        # Act on the earlier form before obtaining a fresh confirmation.
        replay = self.client.post(clearance, first_form, follow=True)

        # Assert that only the fresh form can release the laptop.
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, LaptopStatus.MAINTENANCE)
        self.assertContains(replay, 'Refresh the laptop details and confirm again.')
        current_form = self.client.get(detail).context['clearance_form'].initial | {'confirmed': 'on'}
        self.assertContains(self.client.post(clearance, current_form, follow=True), 'Maintenance cleared.')
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, LaptopStatus.AVAILABLE)
        second_loan.refresh_from_db()
        self.assertEqual(second_loan.review_outcome, ReviewOutcome.MAINTENANCE)

    @override_settings(DEBUG=False)
    def test_production_error_responses_do_not_disclose_foreign_inspection_data(self):
        collection = self.collect()
        collection.items.filter(component=InspectionComponent.BODY_HINGES).update(
            observations='PRIVATE-COLLECTION-OBSERVATION',
        )
        before = list(collection.items.order_by('pk').values())
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.other)
        browser.get(reverse('dashboard'))
        token = browser.cookies['csrftoken'].value
        headers = {'X-CSRFToken': token}

        for response, status in (
            (browser.get(self.route('loan_detail')), 404),
            (browser.post(self.route('loan_collect'), self.payload(), headers=headers), 404),
            (browser.post(self.route('loan_return'), self.payload(), headers=headers), 403),
            (browser.post(self.route('loan_collect'), self.payload()), 403),
        ):
            with self.subTest(status=status):
                for private_value in (
                    self.owner.username, self.laptop.asset_tag, 'PRIVATE-COLLECTION-OBSERVATION', 'DEBUG = True',
                ):
                    self.assertNotContains(response, private_value, status_code=status)
        self.assertEqual(list(collection.items.order_by('pk').values()), before)
        self.assert_status(LoanStatus.ACTIVE, LaptopStatus.ON_LOAN)

    # Leave the pending loan intact after rejected requests.
    def test_lifecycle_endpoints_enforce_roles_ownership_methods_and_csrf(self):
        endpoints = (
            (self.route('loan_collect'), self.owner, self.staff),
            (self.route('loan_return'), self.staff, self.owner),
            (self.route('loan_review'), self.staff, self.owner),
            (reverse('laptop_clear_maintenance', args=[self.laptop.pk]), self.staff, self.owner),
        )
        secured = Client(enforce_csrf_checks=True)
        for path, allowed, denied in endpoints:
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path).status_code, 302)
                self.client.force_login(allowed)
                self.assertEqual(self.client.get(path).status_code, 405)
                secured.force_login(allowed)
                self.assertEqual(secured.post(path).status_code, 403)
                for user in (denied, self.conflicting, self.no_role):
                    self.client.force_login(user)
                    self.assertEqual(self.client.post(path).status_code, 403)
                self.client.logout()

        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.route('loan_collect'), self.payload()).status_code, 404)
        self.assertFalse(Inspection.objects.exists())
        self.assert_status(LoanStatus.PENDING_COLLECTION, LaptopStatus.RESERVED)
        with self.assertRaises(PermissionDenied):
            submit_return(actor=self.owner, loan_id=self.loan.pk, items=checklist())
        with self.assertRaises(PermissionDenied):
            review_return(actor=self.owner, loan_id=self.loan.pk, outcome=ReviewOutcome.AVAILABLE)
        with self.assertRaises(PermissionDenied):
            clear_maintenance(
                actor=self.owner, laptop_id=self.laptop.pk, confirmed=True,
                expected_updated_at=self.laptop.updated_at,
            )


# Exercise competing submissions against one committed reservation.
class ConcurrentInspectionTests(TransactionTestCase):
    def test_competing_collections_leave_one_complete_record(self):
        users = get_user_model().objects
        staff = users.create_user(username='p5_race_staff')
        staff.groups.add(Group.objects.create(name=STAFF_ROLE))
        student = users.create_user(username='p5_race_student')
        student.groups.add(Group.objects.create(name=STUDENT_ROLE))
        laptop = Laptop.objects.create(asset_tag='P5-RACE', manufacturer='Example', model='Training')
        loan = allocate_loan(
            actor=staff, laptop_id=laptop.pk, student_id=student.pk, expected_return_date=timezone.localdate(),
        )
        ready = Barrier(2, timeout=5)

        def compete():
            try:
                actor = users.get(pk=student.pk)
                ready.wait()
                return submit_collection(actor=actor, loan_id=loan.pk, items=checklist()).pk
            except LoanOperationError:
                return None
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(compete)
            second = executor.submit(compete)
            outcomes = (first.result(), second.result())

        inspection = loan.inspections.get(inspection_type=InspectionType.COLLECTION)
        self.assertCountEqual(outcomes, (inspection.pk, None))
        self.assertEqual(inspection.items.count(), 5)
        loan.refresh_from_db()
        laptop.refresh_from_db()
        self.assertEqual((loan.status, laptop.status), (LoanStatus.ACTIVE, LaptopStatus.ON_LOAN))
