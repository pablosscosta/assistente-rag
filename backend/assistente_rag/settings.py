"""Django settings. Every environment-specific value comes from environment variables.

See backend/.env.example for the full list of variables.
"""

from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

from assistente_rag import env

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

SECRET_KEY = env.get_str("DJANGO_SECRET_KEY")
DEBUG = env.get_bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.get_list("DJANGO_ALLOWED_HOSTS", default=[])
# The admin is served over HTTPS on its own domain in production.
CSRF_TRUSTED_ORIGINS = env.get_list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "bots",
    "knowledge",
    "chat",
    "evaluation",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves the admin's static files in production, where there is no separate web server.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "assistente_rag.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "assistente_rag.wsgi.application"
ASGI_APPLICATION = "assistente_rag.asgi.application"

# PostgreSQL with pgvector is required: vector columns do not exist in SQLite (ADR 0005).
DATABASES = {"default": dj_database_url.parse(env.get_str("DATABASE_URL"))}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Usage counters for the chat live here: a table shared by every worker (createcachetable).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache",
    }
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

if not DEBUG:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        # Compressed files with content hashes in their names, safe to cache for a long time.
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
    # Production runs behind the hosting provider's HTTPS proxy.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env.get_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    SECURE_HSTS_SECONDS = env.get_int("DJANGO_SECURE_HSTS_SECONDS", default=3600)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# Embeddings: any provider with an OpenAI-compatible /embeddings endpoint (ADR 0004).
# Local development uses Ollama; the demo uses Cloudflare Workers AI. Both serve bge-m3.
EMBEDDING_BASE_URL = env.get_str("EMBEDDING_BASE_URL", default="http://localhost:11434/v1")
EMBEDDING_MODEL = env.get_str("EMBEDDING_MODEL", default="bge-m3")
EMBEDDING_API_KEY = env.get_optional_str("EMBEDDING_API_KEY")

# LLM: any provider with an OpenAI-compatible /chat/completions endpoint (ADR 0004).
LLM_BASE_URL = env.get_str("LLM_BASE_URL", default="http://localhost:11434/v1")
LLM_MODEL = env.get_str("LLM_MODEL", default="gemma3:4b")
LLM_API_KEY = env.get_optional_str("LLM_API_KEY")
# Low by default: answers should repeat the sources, and evaluation runs should be comparable.
LLM_TEMPERATURE = env.get_float("LLM_TEMPERATURE", default=0.2)

# Chat limits for a public demo (ADR 0009). The daily limit per bot stays below the free
# quota of the LLM provider, so the demo stops gracefully instead of failing.
CHAT_MAX_QUESTION_CHARS = env.get_int("CHAT_MAX_QUESTION_CHARS", default=500)
CHAT_MAX_HISTORY_MESSAGES = env.get_int("CHAT_MAX_HISTORY_MESSAGES", default=6)
CHAT_MAX_HISTORY_CHARS = env.get_int("CHAT_MAX_HISTORY_CHARS", default=4000)
CHAT_SEARCH_RESULTS = env.get_int("CHAT_SEARCH_RESULTS", default=4)
CHAT_RATE_LIMIT_PER_MINUTE = env.get_int("CHAT_RATE_LIMIT_PER_MINUTE", default=10)
CHAT_DAILY_LIMIT_PER_BOT = env.get_int("CHAT_DAILY_LIMIT_PER_BOT", default=200)
# Proxies in front of the app that append to X-Forwarded-For (Render: 1). 0 ignores the header.
CHAT_TRUSTED_PROXIES = env.get_int("CHAT_TRUSTED_PROXIES", default=0)
