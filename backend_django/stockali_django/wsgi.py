"""WSGI config for stockali_django project."""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "stockali_django.settings")
application = get_wsgi_application()
