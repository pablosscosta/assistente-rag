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
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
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

# Embeddings: any provider with an OpenAI-compatible /embeddings endpoint (ADR 0004).
# Local development uses Ollama; the demo uses Cloudflare Workers AI. Both serve bge-m3.
EMBEDDING_BASE_URL = env.get_str("EMBEDDING_BASE_URL", default="http://localhost:11434/v1")
EMBEDDING_MODEL = env.get_str("EMBEDDING_MODEL", default="bge-m3")
EMBEDDING_API_KEY = env.get_optional_str("EMBEDDING_API_KEY")

# LLM: any provider with an OpenAI-compatible /chat/completions endpoint (ADR 0004).
LLM_BASE_URL = env.get_str("LLM_BASE_URL", default="http://localhost:11434/v1")
LLM_MODEL = env.get_str("LLM_MODEL", default="qwen3:4b")
LLM_API_KEY = env.get_optional_str("LLM_API_KEY")
