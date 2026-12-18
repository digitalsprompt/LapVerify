# Verify session, role, ownership and read-only administration boundaries.

import re
from datetime import date
from io import StringIO
from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group, Permission
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import InspectionComponent, InspectionType, ItemCondition, Laptop, Loan
from .permissions import STAFF_ROLE, STUDENT_ROLE, can_access_loan, is_lapverify_staff


class SecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('configure_roles', stdout=StringIO())
        cls.password = token_urlsafe(24)
        users = get_user_model().objects
        cls.student = users.create_user(username='fixture_student', password=cls.password)
        cls.other_student = users.create_user(username='fixture_other')
        cls.staff = users.create_user(username='fixture_staff', password=cls.password)
        cls.admin_flag_only = users.create_user(username='fixture_admin_flag', is_staff=True)
        cls.conflicted = users.create_user(username='fixture_conflict', is_staff=True)
        student = Group.objects.get(name=STUDENT_ROLE)
        staff = Group.objects.get(name=STAFF_ROLE)
        cls.student.groups.add(student)
        cls.other_student.groups.add(student)
        cls.staff.groups.add(staff)
        cls.conflicted.groups.add(student, staff)
        cls.laptop = Laptop.objects.create(asset_tag='TEST-AUTH', manufacturer='Example', model='One')
        cls.loan = Loan.objects.create(
            laptop=cls.laptop, student=cls.student, created_by=cls.staff,
            expected_return_date=date(2099, 1, 15),
        )
        cls.inspection = cls.loan.inspections.create(
            inspected_by=cls.student, inspection_type=InspectionType.COLLECTION,
        )
        cls.item = cls.inspection.items.create(
            component=InspectionComponent.SCREEN_DISPLAY, condition=ItemCondition.GOOD,
        )

    def test_both_roles_log_in_and_see_their_dashboard_identity(self):
        for user, role in ((self.student, STUDENT_ROLE), (self.staff, STAFF_ROLE)):
            with self.subTest(role=role):
                self.client.logout()
                response = self.client.post(reverse('login'), {
                    'username': user.username, 'password': self.password,
                })
                self.assertRedirects(response, reverse('dashboard'))
                self.assertRedirects(self.client.get(reverse('login')), reverse('dashboard'))
                dashboard = self.client.get(reverse('dashboard'))
                self.assertContains(dashboard, f'<h1>Hello, {user.username}</h1>', html=True)
                self.assertContains(
                    dashboard,
                    f'<p class="role-badge"><span class="visually-hidden">Application role </span>{role}</p>',
                    html=True,
                )

    def test_incorrect_credentials_show_feedback_and_do_not_authenticate(self):
        response = self.client.post(reverse('login'), {
            'username': self.student.username, 'password': self.password + '-incorrect',
        })
        self.assertContains(response, 'Please enter a correct username and password.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_always_redirects_to_dashboard_regardless_of_next(self):
        for destination in ('https://example.invalid/', reverse('login'), reverse('home')):
            with self.subTest(destination=destination):
                self.client.logout()
                response = self.client.post(reverse('login'), {
                    'username': self.student.username, 'password': self.password,
                    'next': destination,
                })
                self.assertRedirects(response, reverse('dashboard'))

    def test_anonymous_dashboard_access_redirects_to_login(self):
        url = reverse('dashboard')
        self.assertRedirects(self.client.get(url), f'{reverse("login")}?next={url}')

    # Cover the protected detail pages and invalid form render paths.
    @override_settings(DEBUG=False)
    def test_private_dashboard_html_is_not_cacheable(self):
        operations = (
            (self.student, 'get', reverse('dashboard')),
            (self.student, 'get', reverse('loan_detail', args=[self.loan.pk])),
            (self.staff, 'get', reverse('laptop_detail', args=[self.laptop.pk])),
            (self.staff, 'post', reverse('loan_allocate')),
        )
        for actor, method, url in operations:
            with self.subTest(method=method, url=url):
                self.client.force_login(actor)
                response = getattr(self.client, method)(url)
                self.assertContains(response, self.laptop.asset_tag)
                directives = {part.strip() for part in response.get('Cache-Control', '').split(',')}
                self.assertIn('no-store', directives)
                self.assertIn('private', directives)

    def test_missing_or_conflicting_roles_have_no_dashboard_access(self):
        for user in (self.admin_flag_only, self.conflicted):
            with self.subTest(user=user):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse('dashboard')).status_code, 403)

    def test_loan_access_requires_ownership_for_students(self):
        self.assertTrue(can_access_loan(self.student, self.loan))
        self.assertFalse(can_access_loan(self.other_student, self.loan))
        self.assertTrue(can_access_loan(self.staff, self.loan))
        for user in (AnonymousUser(), self.admin_flag_only, self.conflicted):
            self.assertFalse(can_access_loan(user, self.loan))

    def test_denied_dashboard_renders_safe_error_page_with_logout(self):
        for user in (self.admin_flag_only, self.conflicted):
            with self.subTest(user=user):
                self.client.force_login(user)
                response = self.client.get(reverse('login'), follow=True)
                self.assertEqual(response.redirect_chain, [(reverse('dashboard'), 302)])
                self.assertTemplateUsed(response, '403.html')
                self.assertContains(response, '<h1>Access Denied</h1>', status_code=403, html=True)
                self.assertContains(response, 'You do not have permission to access this page.', status_code=403)
                self.assertContains(response, 'vendor/bootstrap/bootstrap.min.css', status_code=403)
                self.assertContains(
                    response, f'<a href="{reverse("home")}" class="btn btn-primary">Return to homepage</a>',
                    status_code=403, html=True,
                )
                self.assertContains(response, f'<form method="post" action="{reverse("logout")}">', status_code=403)
                self.assertContains(response, '>Log out</button>', status_code=403)
                self.assertNotContains(response, user.username, status_code=403)
                self.assertNotContains(response, self.laptop.asset_tag, status_code=403)
                self.assertTemplateNotUsed(response, 'dashboard.html')

    # Let a signed-in user end their session after a role-based denial.
    def test_denied_users_can_log_out_using_csrf_token_from_error_page(self):
        dashboard = reverse('dashboard')
        logout = reverse('logout')
        for user in (self.admin_flag_only, self.conflicted):
            with self.subTest(user=user):
                browser = Client(enforce_csrf_checks=True)
                browser.force_login(user)
                response = browser.get(dashboard)
                self.assertEqual(response.status_code, 403)
                token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', response.content.decode())
                self.assertIsNotNone(token)
                self.assertEqual(browser.post(logout).status_code, 403)
                self.assertEqual(browser.get(dashboard).status_code, 403)
                self.assertRedirects(browser.post(logout, {'csrfmiddlewaretoken': token[1]}), reverse('home'))
                self.assertRedirects(browser.get(dashboard), f'{reverse("login")}?next={dashboard}')

    def test_staff_check_uses_application_role_and_requires_active_user(self):
        self.assertFalse(self.staff.is_staff)
        self.assertTrue(is_lapverify_staff(self.staff))
        for user in (self.student, self.admin_flag_only, self.conflicted, AnonymousUser()):
            self.assertFalse(is_lapverify_staff(user))
        self.staff.is_active = False
        self.assertFalse(is_lapverify_staff(self.staff))

    def test_get_logout_is_rejected_without_ending_session(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)

    def test_logout_requires_csrf_and_valid_post_ends_session(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.student)
        dashboard = reverse('dashboard')
        self.assertContains(browser.get(dashboard), 'csrfmiddlewaretoken')
        self.assertEqual(browser.post(reverse('logout')).status_code, 403)
        self.assertEqual(browser.get(dashboard).status_code, 200)
        token = browser.cookies['csrftoken'].value
        response = browser.post(reverse('logout'), {'csrfmiddlewaretoken': token})
        self.assertRedirects(response, reverse('home'))
        self.assertRedirects(browser.get(dashboard), f'{reverse("login")}?next={dashboard}')

    def test_login_requires_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        response = browser.post(reverse('login'), {
            'username': self.student.username, 'password': self.password,
        })
        self.assertEqual(response.status_code, 403)

    def test_password_is_hashed_by_django(self):
        self.student.refresh_from_db()
        self.assertNotEqual(self.student.password, self.password)
        self.assertTrue(self.student.check_password(self.password))
        self.assertFalse(self.student.check_password(self.password + '-incorrect'))

    def test_group_configuration_is_idempotent_and_grants_only_staff_read_permissions(self):
        for _ in range(2):
            call_command('configure_roles', stdout=StringIO())
        self.assertEqual(Group.objects.filter(name__in=(STUDENT_ROLE, STAFF_ROLE)).count(), 2)
        self.assertFalse(Group.objects.get(name=STUDENT_ROLE).permissions.exists())
        self.assertSetEqual(
            set(Group.objects.get(name=STAFF_ROLE).permissions.values_list('codename', flat=True)),
            {'view_laptop', 'view_loan', 'view_inspection', 'view_inspectionitem'},
        )
        self.assertTrue(self.staff.groups.filter(name=STAFF_ROLE).exists())

    def test_lapverify_admin_denies_ineligible_roles_even_with_direct_permission(self):
        permission = Permission.objects.get(content_type__app_label='loans', codename='view_loan')
        for user in (self.student, self.admin_flag_only, self.conflicted):
            with self.subTest(user=user):
                user.is_staff = True
                user.save(update_fields=['is_staff'])
                user.user_permissions.add(permission)
                self.client.force_login(user)
                response = self.client.get(reverse('admin:loans_loan_changelist'))
                self.assertEqual(response.status_code, 403)

    def test_staff_role_does_not_grant_django_admin_access(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('admin:loans_loan_changelist'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('admin:login')))

    # Admit Staff with admin access and reject direct domain writes.
    def test_staff_admin_domain_access_is_read_only(self):
        self.staff.is_staff = True
        self.staff.save(update_fields=['is_staff'])
        self.client.force_login(self.staff)
        for record in (self.laptop, self.loan, self.inspection, self.item):
            model_name = record._meta.model_name
            with self.subTest(model=model_name):
                prefix = f'admin:loans_{model_name}'
                detail = reverse(f'{prefix}_change', args=[record.pk])
                delete = reverse(f'{prefix}_delete', args=[record.pk])
                self.assertEqual(self.client.get(reverse(f'{prefix}_changelist')).status_code, 200)
                self.assertEqual(self.client.get(detail).status_code, 200)
                self.assertEqual(self.client.post(detail, {'_save': 'Save'}).status_code, 403)
                self.assertEqual(self.client.get(reverse(f'{prefix}_add')).status_code, 403)
                self.assertEqual(self.client.post(delete, {'post': 'yes'}).status_code, 403)
                self.assertTrue(type(record).objects.filter(pk=record.pk).exists())
