"""Settings used by pytest."""

from .base import *  # noqa: F403

DEBUG = True  # allow fake webhook without secret in tests
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
FAKE_PAYMENT_WEBHOOK_SECRET = ""  # open stub in tests
ALLOW_LEGACY_ONE_SHOT_PAY = True  # many suite tests still use one-shot pay
ALLOW_OPEN_REGISTRATION = True  # auth suite + smoke create Users via API

# Celery: execute tasks synchronously in tests (no broker needed)
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_BROKER_URL = "memory://"
