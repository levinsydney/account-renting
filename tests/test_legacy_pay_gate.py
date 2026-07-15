"""Legacy one-shot pay is gated by ALLOW_LEGACY_ONE_SHOT_PAY."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing

User = get_user_model()


@pytest.mark.django_db
@override_settings(ALLOW_LEGACY_ONE_SHOT_PAY=False)
def test_legacy_pay_disabled_returns_404() -> None:
    seller = User.objects.create_user(username="lg_s", password="secure-pass-123")
    buyer = User.objects.create_user(username="lg_b", password="secure-pass-123")
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="L",
        description="",
        rent="10.00",
        deposit="10.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    client = APIClient()
    client.force_authenticate(user=buyer)
    order_id = client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    response = client.post(reverse("order-pay", args=[order_id]))
    assert response.status_code == status.HTTP_404_NOT_FOUND
