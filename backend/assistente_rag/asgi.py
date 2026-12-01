"""ASGI entry point: the chat streams answers with async views (ADR 0003)."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "assistente_rag.settings")

application = get_asgi_application()
