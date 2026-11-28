"""Punto de entrada WSGI para el servidor de aplicaciones (waitress, gunicorn, …).

Por omisión carga `config.settings.prod`: un servidor de aplicaciones sólo corre en
producción. `manage.py runserver` fija antes `config.settings.dev`, así que no le afecta.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
