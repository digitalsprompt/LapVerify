# Verify hosted settings with isolated process environments.

import json
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys

from django.test import SimpleTestCase


class RenderSettingsTests(SimpleTestCase):
    def setUp(self):
        self.password = token_urlsafe(24)
        self.url = f'postgresql://sample_user:{self.password}@database.example.invalid/lapverify'
        self.env = {
            **os.environ,
            'DJANGO_SETTINGS_MODULE': 'config.settings_render',
            'DJANGO_SECRET_KEY': token_urlsafe(64),
            'DJANGO_DEBUG': 'true',
            'RENDER': 'true',
            'RENDER_EXTERNAL_HOSTNAME': 'lapverify-example.onrender.com',
            'DATABASE_URL': self.url,
        }
        self.summary = """
import json
import django
from django.conf import settings
from django.http import HttpResponse
from django.middleware.security import SecurityMiddleware
from django.test import RequestFactory

django.setup()
database = settings.DATABASES['default']
security = SecurityMiddleware(lambda request: HttpResponse())
request = RequestFactory().get('/', HTTP_HOST='lapverify-example.onrender.com')
forwarded = RequestFactory().get(
    '/', HTTP_HOST='lapverify-example.onrender.com', HTTP_X_FORWARDED_PROTO='https',
)
redirect = security(request)
secure_response = security(forwarded)
print(json.dumps({
    'debug': settings.DEBUG,
    'engine': database['ENGINE'],
    'options': database.get('OPTIONS', {}),
    'hosts': settings.ALLOWED_HOSTS,
    'origins': settings.CSRF_TRUSTED_ORIGINS,
    'secure_cookies': [settings.SESSION_COOKIE_SECURE, settings.CSRF_COOKIE_SECURE],
    'static_storage': settings.STORAGES['staticfiles']['BACKEND'],
    'http_status': redirect.status_code,
    'redirect': redirect.headers.get('Location'),
    'https_status': secure_response.status_code,
    'hsts': secure_response.headers.get('Strict-Transport-Security'),
}))
"""

    # Use a fresh settings import for each process environment.
    def run_settings(self, **overrides):
        return subprocess.run(
            [sys.executable, '-B', '-c', self.summary],
            cwd=Path(__file__).resolve().parents[1],
            env={name: value for name, value in (self.env | overrides).items() if value is not None},
            capture_output=True, text=True, timeout=15,
        )

    # Check secure defaults and retain stronger database TLS options.
    def test_hosted_profile_requires_tls_and_handles_proxy_https(self):
        result = self.run_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            'debug': False,
            'engine': 'django.db.backends.postgresql',
            'options': {'sslmode': 'require', 'connect_timeout': 10},
            'hosts': ['lapverify-example.onrender.com'],
            'origins': ['https://lapverify-example.onrender.com'],
            'secure_cookies': [True, True],
            'static_storage': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
            'http_status': 301,
            'redirect': 'https://lapverify-example.onrender.com/',
            'https_status': 200,
            'hsts': 'max-age=3600',
        })
        stronger = self.run_settings(DATABASE_URL=f'{self.url}?sslmode=verify-full&channel_binding=require')
        self.assertEqual(stronger.returncode, 0, stronger.stderr)
        self.assertEqual(json.loads(stronger.stdout)['options']['sslmode'], 'verify-full')
        self.assertEqual(json.loads(stronger.stdout)['options']['channel_binding'], 'require')

    # Require hosted credentials directly from the process environment.
    def test_missing_host_database_or_secret_fails_without_using_dotenv(self):
        for name in ('DJANGO_SECRET_KEY', 'DATABASE_URL', 'RENDER_EXTERNAL_HOSTNAME'):
            with self.subTest(name=name):
                result = self.run_settings(**{name: None})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f'Set {name} in the hosted environment.', result.stderr)

    # Reject unsafe settings without leaking fixture credentials.
    def test_unsafe_values_are_rejected_without_echoing_the_connection_password(self):
        cases = (
            ({'DJANGO_SECRET_KEY': 'short'}, 'randomly generated key'),
            ({'RENDER_EXTERNAL_HOSTNAME': '*.onrender.com'}, 'exact .onrender.com hostname'),
            ({'RENDER_EXTERNAL_HOSTNAME': 'https://lapverify.onrender.com'}, 'exact .onrender.com hostname'),
            ({'DATABASE_URL': 'sqlite:///db.sqlite3'}, 'PostgreSQL TCP host'),
            ({'DATABASE_URL': f'{self.url}?sslmode=disable'}, 'must require TLS'),
            ({'DATABASE_URL': self.url.replace('database.example.invalid', 'database.example.invalid:port')},
             'valid PostgreSQL connection URL'),
        )
        for overrides, message in cases:
            with self.subTest(option=next(iter(overrides)), message=message):
                result = self.run_settings(**overrides)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.password in result.stderr)

    def test_render_rejects_local_settings_while_local_development_ignores_database_url(self):
        result = self.run_settings(DJANGO_SETTINGS_MODULE='config.settings')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Render must use config.settings_render with PostgreSQL.', result.stderr)

        result = self.run_settings(DJANGO_SETTINGS_MODULE='config.settings', RENDER='')
        self.assertEqual(result.returncode, 0, result.stderr)
        local = json.loads(result.stdout)
        self.assertEqual(local['engine'], 'django.db.backends.sqlite3')
        self.assertTrue(local['debug'])
        self.assertEqual(local['secure_cookies'], [False, False])
        self.assertEqual(local['http_status'], 200)
