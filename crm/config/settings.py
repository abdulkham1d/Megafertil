"""Django settings for the Mega Fertil CRM.

Everything environment-specific comes from environment variables (infra/.env.example).
Defaults are for a developer laptop: SQLite, eager Celery, no MinIO. The compose stack
sets DATABASE_URL, REDIS_URL and MINIO_* to point at the real services.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
# The website's free test reuses the agent's routing engine (agent/rules); the package
# lives at the repo root next to crm/. The Docker image sets PYTHONPATH=/app as well.
REPO_ROOT = BASE_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "on"}


def database_from_url(url: str) -> dict:
    """postgres://user:pass@host:port/name -> Django DATABASES entry. Empty -> SQLite."""
    if not url:
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ValueError(f"unsupported DATABASE_URL scheme {parsed.scheme!r}")
    # 0 = close after each request. The compose stack runs `runserver`, which serves every
    # request on a new thread: a kept connection is never reused and leaked until Postgres
    # refused clients (2026-09-24). Raise it only behind a real app server (Phase 5).
    conn_max_age = int(env("DJANGO_CONN_MAX_AGE", "0"))
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parsed.path.lstrip("/"),
        "USER": parsed.username or "",
        "PASSWORD": parsed.password or "",
        "HOST": parsed.hostname or "localhost",
        "PORT": str(parsed.port or 5432),
        "CONN_MAX_AGE": conn_max_age,
        "CONN_HEALTH_CHECKS": conn_max_age > 0,
    }


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in env("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "jazzmin",  # admin skin; must precede django.contrib.admin (config/jazzmin.py)
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core.apps.CoreConfig",
    "leads.apps.LeadsConfig",
    "calls.apps.CallsConfig",
    "kb.apps.KbConfig",
    "escalations.apps.EscalationsConfig",
    "website.apps.WebsiteConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {"default": database_from_url(env("DATABASE_URL"))}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# CLAUDE.md section 12: user-facing strings in uz and ru via i18n. The admin runs in
# Russian; an Uzbek catalogue is added when the React CRM view needs it.
LANGUAGE_CODE = "ru"
LANGUAGES = [("ru", "Русский"), ("uz", "Oʻzbekcha")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# ---- Celery ----------------------------------------------------------------------
REDIS_URL = env("REDIS_URL", "")
CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_RESULT_BACKEND = REDIS_URL or "cache+memory://"
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", not REDIS_URL)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TIMEZONE = TIME_ZONE

# ---- MinIO (recordings) ----------------------------------------------------------
MINIO_ENDPOINT = env("MINIO_ENDPOINT", "")  # host:port; empty -> local filesystem fallback
MINIO_ACCESS_KEY = env("MINIO_ROOT_USER", "")
MINIO_SECRET_KEY = env("MINIO_ROOT_PASSWORD", "")
MINIO_SECURE = env_bool("MINIO_SECURE", False)
RECORDINGS_BUCKET = env("RECORDINGS_BUCKET", "recordings")
# Used only when MINIO_ENDPOINT is empty (laptop, tests): recordings go to this folder.
RECORDINGS_LOCAL_DIR = Path(env("RECORDINGS_LOCAL_DIR", str(BASE_DIR / "recordings_local")))

# ---- Website uploads (Phase 3b-2a): product photos, certificates, article covers ---
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media_local")))
MEDIA_BUCKET = env("MEDIA_BUCKET", "site-media")
STORAGES = {
    "default": (
        {"BACKEND": "core.storage.MinioMediaStorage"}
        if MINIO_ENDPOINT
        else {"BACKEND": "django.core.files.storage.FileSystemStorage"}
    ),
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# ---- Website public API (Phase 3b-2a) --------------------------------------------
# Rate limiting and notification throttles live in the cache: Redis in compose,
# in-memory on a laptop / in tests.
CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}
        if REDIS_URL
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}
# How many proxies sit in front of the CRM on the public path (website container = 1):
# the client address is taken that many hops from the right of X-Forwarded-For.
PUBLIC_TRUSTED_PROXIES = int(env("PUBLIC_TRUSTED_PROXIES", "1"))
PUBLIC_RATE_LIMITS = {  # (hits, seconds) per client address
    "write": (int(env("PUBLIC_RATE_WRITE", "20")), 600),
    "autosave": (int(env("PUBLIC_RATE_AUTOSAVE", "300")), 600),
}
# Owner preview of an unapproved test definition on the dev stack.
WEBSITE_TEST_PREVIEW = env_bool("WEBSITE_TEST_PREVIEW", False)
# The call language for a number with no lead (owner decision 2026-10-04: Uzbek).
AGENT_DEFAULT_LANGUAGE = env("AGENT_DEFAULT_LANGUAGE", "uz")
# Where the admin lives, for links in manager notifications.
PUBLIC_CRM_URL = env("PUBLIC_CRM_URL", "http://localhost:8010")
# Manager notifications: email only when both are set (else a log line).
MANAGER_EMAIL = env("MANAGER_EMAIL", "")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "crm@megafertil.local")
# Payment adapter (website/payments): "manual" is the only provider until the owner
# chooses one; the manager confirms each order and sets its status by hand.
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", "manual")

# ---- KB retrieval (Phase 1) ------------------------------------------------------
KB_EMBEDDING_MODEL = env("KB_EMBEDDING_MODEL", "intfloat/multilingual-e5-large")
# Load the embedding model at process start (web service only; see kb/apps.py).
KB_EMBEDDING_WARMUP = env("KB_EMBEDDING_WARMUP", "0") == "1"
# Fusion calibration (kb/retrieval.py); values from docs/DECISIONS.md.
KB_RETRIEVAL_COS_LO = float(env("KB_RETRIEVAL_COS_LO", "0.86"))
KB_RETRIEVAL_COS_HI = float(env("KB_RETRIEVAL_COS_HI", "0.965"))
# PostgreSQL text-search configuration per KB language (no Uzbek dictionary ships with
# PostgreSQL, so uz falls back to the language-agnostic "simple" config).
KB_FTS_CONFIG = {"ru": "russian", "uz": "simple"}

# ---- Security headers (production values; DEBUG turns the redirect off) ----------
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = SECURE_SSL_REDIRECT
CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT
X_FRAME_OPTIONS = "DENY"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}

# ---- Admin skin (django-jazzmin) --------------------------------------------------------
from config.jazzmin import JAZZMIN_SETTINGS, JAZZMIN_UI_TWEAKS  # noqa: E402, F401
