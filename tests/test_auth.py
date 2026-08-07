"""Auth + current-user seams (ticket 02)."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.mark.django_db
def test_register_creates_user(api_client: APIClient) -> None:
    url = reverse("auth-register")
    response = api_client.post(
        url,
        {"username": "seller1", "password": "secure-pass-123"},
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["username"] == "seller1"
    assert User.objects.filter(username="seller1").exists()


@pytest.mark.django_db
def test_register_closed_does_not_create_user(api_client: APIClient, settings) -> None:
    """Open password register is a dev/test identity shim; beta can close it."""
    settings.ALLOW_OPEN_REGISTRATION = False
    response = api_client.post(
        reverse("auth-register"),
        {"username": "blocked_user", "password": "secure-pass-123"},
        format="json",
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert User.objects.filter(username="blocked_user").exists() is False


@pytest.mark.django_db
def test_login_returns_jwt_pair(api_client: APIClient) -> None:
    User.objects.create_user(username="buyer1", password="secure-pass-123")
    url = reverse("auth-token")
    response = api_client.post(
        url,
        {"username": "buyer1", "password": "secure-pass-123"},
        format="json",
    )
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert "access" in body
    assert "refresh" in body


@pytest.mark.django_db
def test_me_requires_authentication(api_client: APIClient) -> None:
    url = reverse("api-me")
    response = api_client.get(url)
    # DRF: 403 when no credentials; 401 when credentials invalid
    assert response.status_code in (
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    )


@pytest.mark.django_db
def test_me_returns_current_user(api_client: APIClient) -> None:
    user = User.objects.create_user(username="me_user", password="secure-pass-123")
    api_client.force_authenticate(user=user)
    url = reverse("api-me")
    response = api_client.get(url)
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["id"] == user.pk
    assert body["username"] == "me_user"
    assert body["is_staff"] is False


@pytest.mark.django_db
def test_me_with_jwt_access_token(api_client: APIClient) -> None:
    User.objects.create_user(username="jwt_user", password="secure-pass-123")
    token_response = api_client.post(
        reverse("auth-token"),
        {"username": "jwt_user", "password": "secure-pass-123"},
        format="json",
    )
    access = token_response.json()["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    response = api_client.get(reverse("api-me"))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["username"] == "jwt_user"


@pytest.mark.django_db
def test_register_rejects_duplicate_username(api_client: APIClient) -> None:
    User.objects.create_user(username="taken", password="secure-pass-123")
    response = api_client.post(
        reverse("auth-register"),
        {"username": "taken", "password": "secure-pass-123"},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_duplicate_username_error_is_fielded_under_username(api_client: APIClient) -> None:
    # Normal path: RegisterSerializer.validate_username catches the duplicate and
    # fields it under "username". Pins the duplicate-username error body shape.
    User.objects.create_user(username="taken", password="secure-pass-123")
    response = api_client.post(
        reverse("auth-register"),
        {"username": "taken", "password": "secure-pass-123"},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    body = response.json()
    assert "username" in body
    assert body["username"] == ["A user with that username already exists."]


@pytest.mark.django_db
def test_register_username_race_error_is_fielded_under_username(
    api_client: APIClient, monkeypatch
) -> None:
    # Race path: the serializer's exists() check passes for a fresh username, but the
    # insert hits IntegrityError, so the service's UsernameTakenError flows through the
    # DomainError handler. Pins that this rare path also fields the error under "username".
    from django.db import IntegrityError

    def _raise_integrity(*args, **kwargs):
        raise IntegrityError("simulated race")

    monkeypatch.setattr(User.objects, "create_user", _raise_integrity)
    response = api_client.post(
        reverse("auth-register"),
        {"username": "raced", "password": "secure-pass-123"},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    body = response.json()
    assert "username" in body
    assert body["username"] == ["A user with that username already exists."]


@pytest.mark.django_db
def test_register_rejects_too_short_password(api_client: APIClient) -> None:
    response = api_client.post(
        reverse("auth-register"),
        {"username": "shortpass", "password": "x"},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_manager_staff_user_can_exist_for_admin() -> None:
    """Manager Phase A = staff/superuser for Django Admin."""
    manager = User.objects.create_superuser(
        username="manager",
        email="manager@example.com",
        password="secure-pass-123",
    )
    assert manager.is_staff is True
    assert manager.is_superuser is True
