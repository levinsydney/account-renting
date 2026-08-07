"""Backend private-beta / production-lean settings (API + Admin only).

Fail closed: no Learning-MVP secret default, DEBUG off, open password
register off. Product auth (SMS / WeChat) is still placeholder — seed
Users via Django Admin or createsuperuser.

Usage:
  export DJANGO_SETTINGS_MODULE=config.settings.beta
  export SECRET_KEY=... ALLOWED_HOSTS=api.example.com ...
  python manage.py migrate && gunicorn config.wsgi
"""

from __future__ import annotations

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False

_secret = os.environ.get("SECRET_KEY", "").strip()
if not _secret or _secret.startswith("django-insecure-"):
    raise ImproperlyConfigured(
        "config.settings.beta requires env SECRET_KEY "
        "(non-empty, not the Learning-MVP insecure default)."
    )
SECRET_KEY = _secret

_hosts = os.environ.get("ALLOWED_HOSTS", "").strip()
if not _hosts:
    raise ImproperlyConfigured(
        "config.settings.beta requires env ALLOWED_HOSTS "
        "(comma-separated hostnames)."
    )
ALLOWED_HOSTS = [h.strip() for h in _hosts.split(",") if h.strip()]

# Dev/test identity shim closed on beta hosts.
ALLOW_OPEN_REGISTRATION = False
ALLOW_LEGACY_ONE_SHOT_PAY = False

PAYMENT_GATEWAY = os.environ.get("PAYMENT_GATEWAY", "fake").strip().lower()
FAKE_PAYMENT_WEBHOOK_SECRET = os.environ.get("FAKE_PAYMENT_WEBHOOK_SECRET", "")
if PAYMENT_GATEWAY == "fake" and not FAKE_PAYMENT_WEBHOOK_SECRET:
    raise ImproperlyConfigured(
        "config.settings.beta with PAYMENT_GATEWAY=fake requires "
        "FAKE_PAYMENT_WEBHOOK_SECRET (non-empty)."
    )

CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL", "redis://localhost:6379/0"
)
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND", CELERY_BROKER_URL
)

# Optional DB: require ENGINE + NAME together; otherwise keep base SQLite.
_db_engine = os.environ.get("DATABASE_ENGINE", "").strip()
_db_name = os.environ.get("DATABASE_NAME", "").strip()
if _db_engine or _db_name:
    if not _db_engine or not _db_name:
        raise ImproperlyConfigured(
            "config.settings.beta database override requires both "
            "DATABASE_ENGINE and DATABASE_NAME (or neither, for SQLite)."
        )
    DATABASES = {
        "default": {
            "ENGINE": _db_engine,
            "NAME": _db_name,
            "USER": os.environ.get("DATABASE_USER", ""),
            "PASSWORD": os.environ.get("DATABASE_PASSWORD", ""),
            "HOST": os.environ.get("DATABASE_HOST", ""),
            "PORT": os.environ.get("DATABASE_PORT", ""),
        }
    }

STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405
_media = os.environ.get("MEDIA_ROOT", "").strip()
MEDIA_ROOT = Path(_media) if _media else (BASE_DIR / "media")  # noqa: F405
