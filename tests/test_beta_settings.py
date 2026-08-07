"""Beta settings import seam — fail-closed boot (Phase E review cleanup)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _run_beta_setup(extra_env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Import config.settings.beta in a clean process (isolated from pytest settings)."""
    env = os.environ.copy()
    env.pop("DJANGO_SETTINGS_MODULE", None)
    # Avoid leaking open-register / gateway from the parent shell into beta defaults.
    for key in (
        "SECRET_KEY",
        "ALLOWED_HOSTS",
        "PAYMENT_GATEWAY",
        "FAKE_PAYMENT_WEBHOOK_SECRET",
        "ALLOW_OPEN_REGISTRATION",
        "DATABASE_ENGINE",
        "DATABASE_NAME",
        "DATABASE_USER",
        "DATABASE_PASSWORD",
        "DATABASE_HOST",
        "DATABASE_PORT",
        "MEDIA_ROOT",
    ):
        env.pop(key, None)
    env["PYTHONPATH"] = str(REPO)
    env.update(extra_env)
    code = (
        "import os\n"
        "os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.beta'\n"
        "import django\n"
        "django.setup()\n"
        "from django.conf import settings\n"
        "from pathlib import Path\n"
        "assert settings.DEBUG is False\n"
        "assert settings.ALLOW_OPEN_REGISTRATION is False\n"
        "assert settings.ALLOW_LEGACY_ONE_SHOT_PAY is False\n"
        "assert isinstance(settings.MEDIA_ROOT, Path)\n"
        "print('OK')\n"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _minimal_beta_env(**overrides: str) -> dict[str, str]:
    env = {
        "SECRET_KEY": "beta-test-secret-key-not-insecure",
        "ALLOWED_HOSTS": "localhost",
        "PAYMENT_GATEWAY": "fake",
        "FAKE_PAYMENT_WEBHOOK_SECRET": "webhook-secret",
    }
    env.update(overrides)
    return env


def test_beta_settings_boot_ok_with_required_env() -> None:
    result = _run_beta_setup(_minimal_beta_env())
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout


def test_beta_settings_reject_insecure_secret() -> None:
    result = _run_beta_setup(
        _minimal_beta_env(SECRET_KEY="django-insecure-still-bad")
    )
    assert result.returncode != 0
    assert "SECRET_KEY" in (result.stderr + result.stdout)


def test_beta_settings_require_allowed_hosts() -> None:
    env = _minimal_beta_env()
    del env["ALLOWED_HOSTS"]
    result = _run_beta_setup(env)
    assert result.returncode != 0
    assert "ALLOWED_HOSTS" in (result.stderr + result.stdout)


def test_beta_settings_require_fake_webhook_secret_when_gateway_fake() -> None:
    env = _minimal_beta_env()
    del env["FAKE_PAYMENT_WEBHOOK_SECRET"]
    result = _run_beta_setup(env)
    assert result.returncode != 0
    assert "FAKE_PAYMENT_WEBHOOK_SECRET" in (result.stderr + result.stdout)


def test_beta_settings_reject_database_engine_without_name() -> None:
    """Half-configured DATABASE_* must fail closed, not replace SQLite with empty NAME."""
    result = _run_beta_setup(
        _minimal_beta_env(DATABASE_ENGINE="django.db.backends.postgresql")
    )
    assert result.returncode != 0
    combined = result.stderr + result.stdout
    assert "DATABASE" in combined


def test_base_allow_open_registration_defaults_closed() -> None:
    """Shared base defaults fail closed; local/test opt into the identity shim."""
    env = os.environ.copy()
    env.pop("ALLOW_OPEN_REGISTRATION", None)
    env["PYTHONPATH"] = str(REPO)
    code = (
        "import importlib\n"
        "import sys\n"
        "for name in list(sys.modules):\n"
        "    if name == 'config.settings.base' or name.startswith('config.settings.base.'):\n"
        "        del sys.modules[name]\n"
        "mod = importlib.import_module('config.settings.base')\n"
        "assert mod.ALLOW_OPEN_REGISTRATION is False, mod.ALLOW_OPEN_REGISTRATION\n"
        "assert mod.PAYMENT_GATEWAY == mod.PAYMENT_GATEWAY.lower()\n"
        "print('OK')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout
