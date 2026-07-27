"""Listing create → approve → browse (ticket 04)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import AttributeDefinition, Offering, ServiceType
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing, reject_listing

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="seller1", password="secure-pass-123")


@pytest.fixture
def offering(db):
    call_command("loaddata", "delta_force")
    return Offering.objects.get(
        game__slug="delta_force",
        service_type__code="account_rental",
    )


def _auth(client: APIClient, user) -> APIClient:
    client.force_authenticate(user=user)
    return client


def _listing_payload(offering_id: int, **overrides) -> dict:
    data = {
        "offering_id": offering_id,
        "title": "Good account",
        "description": "Low KD, lots of coins",
        "rent": "10.00",
        "deposit": "20.00",
        "rental_days": 3,
    }
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_create_listing_pending_review(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["status"] == Listing.Status.PENDING_REVIEW
    assert body["title"] == "Good account"
    assert Listing.objects.filter(seller=seller, status=Listing.Status.PENDING_REVIEW).exists()


@pytest.mark.django_db
def test_create_requires_auth(api_client, offering) -> None:
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    )
    assert response.status_code in (
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    )


@pytest.mark.django_db
def test_create_rejects_inactive_offering(api_client, seller, offering) -> None:
    offering.is_active = False
    offering.save()
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_inactive_offering_error_is_fielded_under_offering_id(
    api_client, seller, offering
) -> None:
    # Pins the error-BODY shape: a ListingValidationError must surface under the
    # "offering_id" key (via the DomainError handler), not under "detail". Uses the
    # inactive-offering case because it passes the serializer and fails in the service.
    offering.is_active = False
    offering.save()
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    body = response.json()
    assert "offering_id" in body
    assert body["offering_id"] == ["Offering is not active."]


@pytest.mark.django_db
def test_create_accepts_non_rental_service(api_client, seller, offering) -> None:
    # All active service types are listable — the is_active flag is the only gate
    # (the old ACCOUNT_RENTAL_CODE guard was removed; Django batteries convention).
    other = ServiceType.objects.create(code="companion", name="Companion")
    other_offering = Offering.objects.create(
        game=offering.game, service_type=other, is_active=True
    )
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(other_offering.id),
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    assert Listing.objects.filter(
        seller=seller, offering=other_offering
    ).exists()


@pytest.mark.django_db
def test_validation_rent_deposit_days(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, rent="0", deposit="-1", rental_days=0),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_public_list_only_active_after_approve(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    created = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    ).json()
    listing_id = created["id"]

    # Pending not on public list
    api_client.force_authenticate(user=None)
    public = api_client.get(reverse("listing-list-create"))
    assert public.status_code == status.HTTP_200_OK
    assert all(row["id"] != listing_id for row in public.json())

    listing = Listing.objects.get(pk=listing_id)
    approve_listing(listing=listing)

    public = api_client.get(reverse("listing-list-create"))
    ids = {row["id"] for row in public.json()}
    assert listing_id in ids


@pytest.mark.django_db
def test_public_detail_active_only(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    listing_id = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    ).json()["id"]

    api_client.force_authenticate(user=None)
    pending_detail = api_client.get(reverse("listing-detail", args=[listing_id]))
    assert pending_detail.status_code == status.HTTP_404_NOT_FOUND

    approve_listing(listing=Listing.objects.get(pk=listing_id))
    ok = api_client.get(reverse("listing-detail", args=[listing_id]))
    assert ok.status_code == status.HTTP_200_OK
    assert ok.json()["status"] == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_mine_lists_sellers_listings(api_client, seller, offering) -> None:
    other = User.objects.create_user(username="other", password="secure-pass-123")
    _auth(api_client, seller)
    api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, title="Mine"),
        format="json",
    )
    _auth(api_client, other)
    api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, title="Theirs"),
        format="json",
    )
    _auth(api_client, seller)
    mine = api_client.get(reverse("listing-mine"))
    assert mine.status_code == status.HTTP_200_OK
    titles = {row["title"] for row in mine.json()}
    assert titles == {"Mine"}


@pytest.mark.django_db
def test_reject_listing(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    listing_id = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    ).json()["id"]
    listing = Listing.objects.get(pk=listing_id)
    reject_listing(listing=listing)
    listing.refresh_from_db()
    assert listing.status == Listing.Status.REJECTED
    api_client.force_authenticate(user=None)
    public = api_client.get(reverse("listing-list-create"))
    assert all(row["id"] != listing_id for row in public.json())


# --- Attribute validation (issue 008) ---


@pytest.mark.django_db
def test_create_with_valid_attributes(api_client, seller, offering) -> None:
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=offering.game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
        allowed_values=["Golden Camo", "Dark Matter"],
    )
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, attributes={"skin": "Golden Camo"}),
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["attributes"] == {"skin": "Golden Camo"}


@pytest.mark.django_db
def test_create_rejects_unknown_attribute_key(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, attributes={"foo": "bar"}),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "attributes" in response.json()


@pytest.mark.django_db
def test_create_rejects_missing_required_attribute(api_client, seller, offering) -> None:
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=offering.game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
        is_required=True,
    )
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "attributes" in response.json()


@pytest.mark.django_db
def test_create_rejects_wrong_value_type(api_client, seller, offering) -> None:
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=offering.game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
    )
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, attributes={"skin": 123}),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "attributes" in response.json()


@pytest.mark.django_db
def test_create_rejects_value_not_in_allowed(api_client, seller, offering) -> None:
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=offering.game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
        allowed_values=["Golden Camo", "Dark Matter"],
    )
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, attributes={"skin": "Diamond"}),
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "attributes" in response.json()


@pytest.mark.django_db
def test_create_with_empty_attributes_no_definitions(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, attributes={}),
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_create_without_attributes_field_defaults_empty(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id),
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["attributes"] == {}


@pytest.mark.django_db
def test_service_type_scoped_attribute_validated(api_client, seller, offering) -> None:
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.SERVICE_TYPE,
        service_type=offering.service_type,
        key="rental_terms",
        label="Rental Terms",
        value_type=AttributeDefinition.ValueType.STRING,
        allowed_values=["standard", "premium"],
    )
    _auth(api_client, seller)
    response = api_client.post(
        reverse("listing-list-create"),
        _listing_payload(offering.id, attributes={"rental_terms": "standard"}),
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
