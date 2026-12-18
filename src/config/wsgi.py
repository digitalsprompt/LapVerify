# Expose the WSGI application used by Gunicorn on Render.

import os

from django.core.wsgi import get_wsgi_application

# Preserve the settings profile selected by the startup script.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
