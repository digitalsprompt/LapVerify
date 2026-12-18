# Verify the public homepage content and its bundled stylesheet link.

from django.test import TestCase
from django.templatetags.static import static
from django.urls import reverse


class HomepageTests(TestCase):
    def test_homepage_returns_http_200(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)

    def test_homepage_uses_home_and_base_templates(self):
        response = self.client.get(reverse('home'))

        self.assertTemplateUsed(response, 'home.html')
        self.assertTemplateUsed(response, 'base.html')

    def test_homepage_displays_welcome_message(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, '<h1>Welcome to LapVerify</h1>', html=True)

    def test_homepage_displays_lapverify_navigation(self):
        home_url = reverse('home')
        response = self.client.get(home_url)

        self.assertContains(response, '<nav ')
        self.assertContains(
            response,
            f'<a class="navbar-brand" href="{home_url}">LapVerify</a>',
            html=True,
        )

    def test_homepage_displays_application_description(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, 'Laptop Equipment Loan and Condition Verification System')

    def test_homepage_displays_slogan(self):
        response = self.client.get(reverse('home'))

        self.assertContains(
            response, 'Know the condition. Verify the handover. Protect both parties.'
        )

    def test_homepage_links_local_bootstrap_stylesheet(self):
        response = self.client.get(reverse('home'))
        stylesheet_url = static('vendor/bootstrap/bootstrap.min.css')

        self.assertContains(
            response, f'<link rel="stylesheet" href="{stylesheet_url}">', html=True
        )
