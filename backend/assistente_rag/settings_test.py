"""Settings used by the test suite: production defaults plus test-only overrides."""

import os

os.environ.setdefault(
    "DJANGO_SECRET_KEY", "insecure-key-for-tests-only-padded-to-pass-hmac-length-checks"
)
# The PostgreSQL from docker-compose.yml; CI points DATABASE_URL to its service container.
os.environ.setdefault("DATABASE_URL", "postgres://postgres:postgres@localhost:5433/assistente_rag")

from assistente_rag.settings import *  # noqa: F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SECURE_SSL_REDIRECT = False
# No collectstatic in tests.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# No cache table in tests; each test clears the cache (see conftest.py).
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
