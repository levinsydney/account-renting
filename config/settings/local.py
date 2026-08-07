"""Local development settings."""

from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "testserver"]
FAKE_PAYMENT_WEBHOOK_SECRET = "dev-fake-webhook-secret"
# Convenience for local manual testing; prefer checkout + fake webhook.
ALLOW_LEGACY_ONE_SHOT_PAY = True
# Password register is a dev/test identity shim (not product SMS/WeChat login).
ALLOW_OPEN_REGISTRATION = True

# Browsable API only in local dev
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}
