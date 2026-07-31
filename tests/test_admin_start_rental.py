"""Manager Admin start_rental action (Phase C gap fix)."""

from datetime import timedelta

import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.admin import OrderAdmin
from apps.orders.models import Order

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.get(service_type__code="account_rental")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="adm_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="adm_buyer", password="secure-pass-123")


@pytest.fixture
def staff(db):
    return User.objects.create_superuser(
        username="adm_staff", password="secure-pass-123", email="staff@example.com"
    )


def _asset_verification_order(api_client, buyer, seller, offering) -> Order:
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="ADM",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))
    order = Order.objects.get(pk=order_id)
    order.acknowledge_seller(seller)
    order.confirm_login(buyer)
    order.confirm_login(seller)
    return order


def _admin_request(staff, method: str = "post"):
    factory = RequestFactory()
    request = factory.post("/") if method == "post" else factory.get("/")
    request.user = staff
    # messages framework requires session + storage
    setattr(request, "session", {})
    messages = FallbackStorage(request)
    setattr(request, "_messages", messages)
    return request


@pytest.mark.django_db
def test_admin_start_rental_promotes_asset_verification(
    api_client, buyer, seller, offering, staff
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    assert order.status == Order.Status.ASSET_VERIFICATION

    admin = OrderAdmin(Order, AdminSite())
    request = _admin_request(staff)
    admin.start_rental_selected(request, Order.objects.filter(pk=order.pk))

    order.refresh_from_db()
    assert order.status == Order.Status.ACTIVE_RENTAL


@pytest.mark.django_db
def test_admin_start_rental_skips_wrong_status(
    api_client, buyer, seller, offering, staff
) -> None:
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="ADM2",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))
    order = Order.objects.get(pk=order_id)

    admin = OrderAdmin(Order, AdminSite())
    request = _admin_request(staff)
    admin.start_rental_selected(request, Order.objects.filter(pk=order.pk))

    order.refresh_from_db()
    assert order.status == Order.Status.PAID
