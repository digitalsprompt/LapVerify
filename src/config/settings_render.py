# Configure Render's HTTPS proxy, TLS database and static file serving.

import os
import re

import dj_database_url
from django.core.exceptions import ImproperlyConfigured


# Require a non-blank process value and report only the setting name.
def _required_environment(name):
    value = os.environ.get(name, '')
    if not value.strip():
        raise ImproperlyConfigured(f'Set {name} in the hosted environment.')
    return value


# Validate hosted configuration before the shared settings load a local .env.
_secret_key = _required_environment('DJANGO_SECRET_KEY')
if len(_secret_key) < 50 or len(set(_secret_key)) < 16 or _secret_key.startswith('django-insecure-'):
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be a strong, randomly generated key.')

_hostname = _required_environment('RENDER_EXTERNAL_HOSTNAME')
if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com', _hostname):
    raise ImproperlyConfigured('RENDER_EXTERNAL_HOSTNAME must be the exact .onrender.com hostname.')

_database_url = _required_environment('DATABASE_URL')
try:
    _database = dj_database_url.parse(_database_url, conn_max_age=0)
except ValueError:
    # Suppress the parser's exception context to avoid exposing credentials.
    raise ImproperlyConfigured('DATABASE_URL must be a valid PostgreSQL connection URL.') from None

if (
    _database['ENGINE'] != 'django.db.backends.postgresql'
    or not all(_database.get(field) for field in ('HOST', 'NAME', 'USER', 'PASSWORD'))
    or '/' in _database['HOST'] or _database['HOST'].startswith('@')
):
    raise ImproperlyConfigured('DATABASE_URL must specify a PostgreSQL TCP host, database, user and password.')

# Require encrypted connections and retain stricter certificate verification
# when the deployment supplies it.
_options = _database.setdefault('OPTIONS', {})
if _options.setdefault('sslmode', 'require') not in ('require', 'verify-ca', 'verify-full'):
    raise ImproperlyConfigured('DATABASE_URL must require TLS with sslmode=require, verify-ca or verify-full.')
_options.setdefault('connect_timeout', 10)

from .settings import *  # noqa: E402, F403

SECRET_KEY = _secret_key
DEBUG = False
DATABASES = {'default': _database}
ALLOWED_HOSTS = [_hostname]
CSRF_TRUSTED_ORIGINS = [f'https://{_hostname}']

# Keep the app behind Render's HTTPS edge. Django trusts the scheme that
# the edge forwards when enforcing HTTPS redirects and secure cookies.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Scope HSTS to the assigned hostname without subdomain or preload directives.
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

MIDDLEWARE = [
    MIDDLEWARE[0],
    'whitenoise.middleware.WhiteNoiseMiddleware',
    *MIDDLEWARE[1:],
]
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}
