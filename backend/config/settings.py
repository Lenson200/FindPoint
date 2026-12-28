import logging
import os
import sys
from pathlib import Path

import dj_database_url
import MySQLdb

BASE_DIR = Path(__file__).resolve().parent.parent


def csv_setting(name, default=""):
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "local-development-only-key-8f1c9d72a5e64bbca0d7f3e29a14c685-change-in-production",
)
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() == "true"
TESTING = "test" in sys.argv
DJANGO_ADMIN_PATH = os.getenv(
    "DJANGO_ADMIN_PATH", "findpoint-admin-9e7c2d4a81b6f305c2a94e71"
).strip("/")
if not DJANGO_ADMIN_PATH or "/" in DJANGO_ADMIN_PATH:
    raise ValueError("DJANGO_ADMIN_PATH must be a non-empty path segment")
DJANGO_ADMIN_LOGIN_URL = f"/{DJANGO_ADMIN_PATH}/login/"
PUBLIC_SITE_URL = os.getenv(
    "PUBLIC_SITE_URL", "https://www.findpointco.com"
).rstrip("/")
PREORDERS_PUBLIC_URL = f"{PUBLIC_SITE_URL}/customer/preorders/"
configured_allowed_hosts = csv_setting(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,effective-invention-vx4qw955qg9fp95r-8000.app.github.dev",
)
ALLOWED_HOSTS = list(
    dict.fromkeys(
        configured_allowed_hosts
        + [
            "findpointco.com",
            "www.findpointco.com",
            "findpoint-api-64556029925.me-central1.run.app",
        ]
    )
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts",
    "apps.catalogue",
    "apps.enquiries",
    "apps.bookings",
    "apps.orders",
    "apps.preorders",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "config.middleware.PreorderTrailingSlashMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "config.middleware.CorsMiddleware",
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
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


def database_config():
    database = dj_database_url.config(
        default="mysql://localhost/findpoint", conn_max_age=60
    )
    if DEBUG and database["ENGINE"] == "django.db.backends.mysql":
        params = {
            "db": database["NAME"],
            **database.get("OPTIONS", {}),
        }
        for key in ("USER", "PASSWORD", "HOST", "PORT"):
            if database[key]:
                params["passwd" if key == "PASSWORD" else key.lower()] = database[key]
        params.setdefault("connect_timeout", 3)
        try:
            with MySQLdb.connect(**params):
                pass
        except MySQLdb.OperationalError as error:
            logging.getLogger(__name__).warning(
                "MySQL connection failed; using the separate development SQLite database "
                "until restart. Data is not synchronized: %s", error
            )
            return dj_database_url.parse(f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
    return database


DATABASES = {"default": database_config()}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"request_error": {"()": "config.logging.RequestErrorFormatter"}},
    "handlers": {
        "request_errors": {
            "class": "logging.StreamHandler",
            "level": "WARNING",
            "formatter": "request_error",
        }
    },
    "loggers": {
        "django.request": {
            "handlers": ["request_errors"],
            "level": "WARNING",
            "propagate": False,
        }
    },
    "root": {"handlers": ["request_errors"], "level": "ERROR"},
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = 3600
EMAIL_BACKEND = os.getenv(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("DJANGO_EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.getenv("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("DJANGO_EMAIL_USE_TLS", "false").lower() == "true"
EMAIL_USE_SSL = os.getenv("DJANGO_EMAIL_USE_SSL", "false").lower() == "true"
EMAIL_TIMEOUT = int(os.getenv("DJANGO_EMAIL_TIMEOUT", "15"))
DEFAULT_FROM_EMAIL = os.getenv(
    "DJANGO_DEFAULT_FROM_EMAIL", "FindPoint Operations <no-reply@findpointco.com>"
)
STAFF_PASSWORD_RESET_URL = os.getenv(
    "STAFF_PASSWORD_RESET_URL",
    "https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b",
)
LANGUAGE_CODE = "en-gb"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
GS_BUCKET_NAME = os.getenv("GS_BUCKET_NAME", "")
if GS_BUCKET_NAME:
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.gcloud.GoogleCloudStorage",
            "OPTIONS": {"bucket_name": GS_BUCKET_NAME},
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CODESPACES_FRONTEND_ORIGIN = (
    "https://effective-invention-vx4qw955qg9fp95r-3000.app.github.dev"
)
CORS_ALLOWED_ORIGINS = csv_setting(
    "CORS_ALLOWED_ORIGINS",
    f"http://localhost:3000,{CODESPACES_FRONTEND_ORIGIN}",
)
CSRF_TRUSTED_ORIGINS = csv_setting(
    "CSRF_TRUSTED_ORIGINS",
    f"http://localhost:3000,{CODESPACES_FRONTEND_ORIGIN}",
)
CSRF_FAILURE_VIEW = "config.views.csrf_failure"
CORS_ALLOW_CREDENTIALS = True

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_SAMESITE = "Lax"
if not DEBUG and not TESTING:
    SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "true").lower() == "true"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

