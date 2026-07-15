"""Smoke tests for API liveness (ticket 01)."""

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint_returns_ok() -> None:
    client = APIClient()
    url = reverse("api-health")
    response = client.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok"}


def test_django_checks_pass() -> None:
    """Project configuration is loadable (django check equivalent)."""
    from io import StringIO

    from django.core.management import call_command

    err = StringIO()
    call_command("check", stdout=StringIO(), stderr=err)
    assert err.getvalue() == ""
