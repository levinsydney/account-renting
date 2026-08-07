"""Base settings shared by all environments."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = "django-insecure-change-me-in-production-phase-a-dev-only"

DEBUG = False

ALLOWED_HOSTS: list[str] = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    # Shared infrastructure (system checks, abstract model bases)
    "common.apps.CommonConfig",
    # Domain apps (shells for Phase A; filled in later tickets)
    "apps.users.apps.UsersConfig",
    "apps.catalog.apps.CatalogConfig",
    "apps.listings.apps.ListingsConfig",
    "apps.orders.apps.OrdersConfig",
    "apps.payments.apps.PaymentsConfig",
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

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "EXCEPTION_HANDLER": "common.exception_handler.domain_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SIMPLE_JWT = {
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# OpenAPI schema generation (drf-spectacular) — served at /api/docs/, /api/redoc/, /api/schema/
SPECTACULAR_SETTINGS = {
    "TITLE": "Account Renting API",
    "DESCRIPTION": "Game-account rental marketplace (Phase A rental lifecycle + Phase B payment rails).",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Phase B: payment provider — "fake" | "wechat" | "alipay" (normalized lowercase)
PAYMENT_GATEWAY = os.environ.get("PAYMENT_GATEWAY", "fake").strip().lower()
# Required when set for POST /api/v1/payments/fake/webhook/
FAKE_PAYMENT_WEBHOOK_SECRET = os.environ.get("FAKE_PAYMENT_WEBHOOK_SECRET", "")
# Deprecated one-shot POST /orders/{id}/pay/ (create+succeed). Prefer payments/ + webhook.
ALLOW_LEGACY_ONE_SHOT_PAY = False

# Dev/test identity shim: username/password self-register + JWT.
# Product auth is SMS / WeChat (placeholders). Default fail-closed; local/test opt in.
_allow_reg = os.environ.get("ALLOW_OPEN_REGISTRATION")
if _allow_reg is None:
    ALLOW_OPEN_REGISTRATION = False
else:
    ALLOW_OPEN_REGISTRATION = _allow_reg.strip().lower() in ("1", "true", "yes")

# WeChat Pay H5 (placeholder — leave empty until production keys exist)
WECHAT_PAY_APP_ID = ""
WECHAT_PAY_MCH_ID = ""
WECHAT_PAY_API_KEY = ""
WECHAT_PAY_CERT_PATH = ""
WECHAT_PAY_KEY_PATH = ""
WECHAT_PAY_NOTIFY_URL = ""  # e.g. https://api.example.com/api/v1/payments/wechat/notify/

# Alipay H5 (placeholder)
ALIPAY_APP_ID = ""
ALIPAY_APP_PRIVATE_KEY = ""
ALIPAY_PUBLIC_KEY = ""

# Media files (QR uploads, etc.)
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"
ALIPAY_NOTIFY_URL = ""  # e.g. https://api.example.com/api/v1/payments/alipay/notify/

# Celery (Phase C: active timers for order deadlines)
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
CELERY_TIMEZONE = "UTC"
CELERY_BEAT_SCHEDULE = {
    "process-seller-ack-deadlines": {
        "task": "apps.orders.tasks.process_seller_ack_deadlines",
        "schedule": 300.0,  # every 5 minutes
    },
    "process-login-deadlines": {
        "task": "apps.orders.tasks.process_login_deadlines",
        "schedule": 300.0,  # every 5 minutes
    },
    "process-auto-confirms": {
        "task": "apps.orders.tasks.process_auto_confirms",
        "schedule": 120.0,  # every 2 minutes
    },
    "process-asset-verification-expiry": {
        "task": "apps.orders.tasks.process_asset_verification_expiry",
        "schedule": 120.0,  # every 2 minutes
    },
    "process-expired-reservations": {
        "task": "apps.orders.tasks.process_expired_reservations",
        "schedule": 60.0,  # every 1 minute
    },
}

