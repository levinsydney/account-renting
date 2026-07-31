"""FSM expansion: seller ack, login QR, asset verification (Phase C ticket 02)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.errors import (
    OrderConfirmLoginError,
    OrderForceCancelError,
    OrderTransitionError,
)
from apps.orders.models import LoginQrAsset, Order
from apps.payments.models import Disbursement

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="fsm_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="fsm_buyer", password="secure-pass-123")


def _make_listing(seller, offering, rent="10.00", deposit="20.00") -> Listing:
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="FSM",
        description="",
        rent=rent,
        deposit=deposit,
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


@pytest.fixture
def offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.get(service_type__code="account_rental")


def _paid_order(api_client, buyer, seller, offering) -> Order:
    listing = _make_listing(seller, offering)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))
    return Order.objects.get(pk=order_id)


def _login_pushed_order(api_client, buyer, seller, offering) -> Order:
    order = _paid_order(api_client, buyer, seller, offering)
    order.acknowledge_seller(seller)
    return order


def _asset_verification_order(api_client, buyer, seller, offering) -> Order:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.confirm_login(buyer)
    order.confirm_login(seller)
    return order


def _active_rental_order(api_client, buyer, seller, offering) -> Order:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.start_rental()
    return order


# ── mark_as_paid sets login_deadline_at ────────────────────────────


@pytest.mark.django_db
def test_mark_as_paid_sets_login_deadline(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    assert order.login_deadline_at is not None
    assert order.login_deadline_at == order.paid_at + timedelta(hours=1)


# ── acknowledge_seller ─────────────────────────────────────────────


@pytest.mark.django_db
def test_acknowledge_seller_transitions_to_login_pushed(
    api_client, buyer, seller, offering
) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    order.acknowledge_seller(seller)
    order.refresh_from_db()
    assert order.status == Order.Status.LOGIN_PUSHED
    assert order.seller_acked_at is not None


@pytest.mark.django_db
def test_acknowledge_seller_idempotent(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    order.acknowledge_seller(seller)
    acked_at = order.seller_acked_at
    order.acknowledge_seller(seller)
    order.refresh_from_db()
    assert order.status == Order.Status.LOGIN_PUSHED
    assert order.seller_acked_at == acked_at


@pytest.mark.django_db
def test_acknowledge_non_seller_forbidden(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    with pytest.raises(OrderConfirmLoginError, match="Only the seller") as exc:
        order.acknowledge_seller(buyer)
    assert exc.value.forbidden is True


@pytest.mark.django_db
def test_acknowledge_wrong_status(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    order.acknowledge_seller(seller)
    # Already login_pushed — second call is idempotent (no error)
    order.acknowledge_seller(seller)
    assert order.status == Order.Status.LOGIN_PUSHED


@pytest.mark.django_db
def test_acknowledge_via_api(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=seller)
    resp = api_client.post(reverse("order-acknowledge", args=[order.id]))
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["status"] == Order.Status.LOGIN_PUSHED
    assert resp.json()["seller_acked_at"] is not None


# ── confirm_login → asset_verification ─────────────────────────────


@pytest.mark.django_db
def test_dual_confirm_transitions_to_asset_verification(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.confirm_login(buyer)
    order.confirm_login(seller)
    order.refresh_from_db()
    assert order.status == Order.Status.ASSET_VERIFICATION
    assert order.asset_verification_started_at is not None


@pytest.mark.django_db
def test_confirm_on_asset_verification_idempotent(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    updated = order.confirm_login(buyer)
    assert updated.status == Order.Status.ASSET_VERIFICATION


# ── start_rental ───────────────────────────────────────────────────


@pytest.mark.django_db
def test_start_rental_transitions_to_active_rental(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.start_rental()
    order.refresh_from_db()
    assert order.status == Order.Status.ACTIVE_RENTAL


@pytest.mark.django_db
def test_start_rental_idempotent(api_client, buyer, seller, offering) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.start_rental()
    order.start_rental()
    assert order.status == Order.Status.ACTIVE_RENTAL


@pytest.mark.django_db
def test_start_rental_wrong_status(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    with pytest.raises(OrderTransitionError, match="Cannot start rental"):
        order.start_rental()


# ── report_asset_mismatch ──────────────────────────────────────────


@pytest.mark.django_db
def test_report_mismatch_cancels_and_refunds(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.report_asset_mismatch(buyer)
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    d = Disbursement.objects.get(order=order, type=Disbursement.Type.FULL_REFUND)
    assert d.amount == order.rent + order.handling_fee_amount + order.deposit
    assert d.user_id == order.buyer_id


@pytest.mark.django_db
def test_report_mismatch_persists_force_cancel_reason(
    api_client, buyer, seller, offering
) -> None:
    """Asset mismatch is seller_fault; reason must be stored on the order."""
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.report_asset_mismatch(buyer)
    order.refresh_from_db()
    assert order.force_cancel_reason == Order.ForceCancelReason.SELLER_FAULT


@pytest.mark.django_db
def test_report_mismatch_releases_listing(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.report_asset_mismatch(buyer)
    listing = Listing.objects.get(pk=order.listing_id)
    assert listing.status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_report_mismatch_non_buyer_forbidden(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    with pytest.raises(OrderTransitionError, match="Only the buyer") as exc:
        order.report_asset_mismatch(seller)
    assert exc.value.forbidden is True


@pytest.mark.django_db
def test_report_mismatch_wrong_status(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    with pytest.raises(OrderTransitionError, match="during asset verification"):
        order.report_asset_mismatch(buyer)


@pytest.mark.django_db
def test_report_mismatch_via_api(api_client, buyer, seller, offering) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(reverse("order-report-asset-mismatch", args=[order.id]))
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["status"] == Order.Status.CANCELLED


# ── force_cancel on new statuses ───────────────────────────────────


@pytest.mark.django_db
def test_force_cancel_on_login_pushed(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.force_cancel("seller_fault")
    assert order.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_force_cancel_on_asset_verification(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.force_cancel("seller_fault")
    assert order.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_force_cancel_on_active_rental(api_client, buyer, seller, offering) -> None:
    order = _active_rental_order(api_client, buyer, seller, offering)
    order.force_cancel("seller_fault")
    assert order.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_force_cancel_on_pending_fails(api_client, buyer, seller, offering) -> None:
    listing = _make_listing(seller, offering)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    order = Order.objects.get(pk=order_id)
    with pytest.raises(OrderForceCancelError):
        order.force_cancel("seller_fault")


# ── is_login_stuck computed property ───────────────────────────────


@pytest.mark.django_db
def test_is_login_stuck_false_before_deadline(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    assert order.is_login_stuck is False


@pytest.mark.django_db
def test_is_login_stuck_true_after_deadline(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    Order.objects.filter(pk=order.pk).update(
        login_deadline_at=timezone.now() - timedelta(minutes=1),
    )
    order.refresh_from_db()
    assert order.is_login_stuck is True


@pytest.mark.django_db
def test_is_login_stuck_false_when_not_login_pushed(
    api_client, buyer, seller, offering
) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    Order.objects.filter(pk=order.pk).update(
        login_deadline_at=timezone.now() - timedelta(minutes=1),
    )
    order.refresh_from_db()
    assert order.is_login_stuck is False


# ── order detail exposes refunded_at / force_cancel_reason ─────────


@pytest.mark.django_db
def test_order_detail_includes_refunded_at_and_force_cancel_reason(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    order.report_asset_mismatch(buyer)
    api_client.force_authenticate(user=buyer)
    resp = api_client.get(reverse("order-detail", args=[order.id]))
    assert resp.status_code == status.HTTP_200_OK
    body = resp.json()
    assert "force_cancel_reason" in body
    assert body["force_cancel_reason"] == Order.ForceCancelReason.SELLER_FAULT
    assert "refunded_at" in body


# ── complete on active_rental ──────────────────────────────────────


@pytest.mark.django_db
def test_complete_on_active_rental(api_client, buyer, seller, offering) -> None:
    order = _active_rental_order(api_client, buyer, seller, offering)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    order.complete()
    assert order.status == Order.Status.COMPLETED


# ── LoginQrAsset upload ────────────────────────────────────────────


def _jpeg_bytes() -> bytes:
    return b"\xff\xd8\xff\xe0" + b"\x00" * 100


def _png_bytes() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 100


@pytest.mark.django_db
def test_upload_qr_success(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr.jpg", _jpeg_bytes(), content_type="image/jpeg")},
        format="multipart",
    )
    assert resp.status_code == status.HTTP_201_CREATED
    assert "image_url" in resp.json()
    assert LoginQrAsset.objects.filter(order=order, is_active=True).count() == 1


@pytest.mark.django_db
def test_upload_qr_png(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr.png", _png_bytes(), content_type="image/png")},
        format="multipart",
    )
    assert resp.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_upload_qr_replaces_old(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr1.jpg", _jpeg_bytes(), content_type="image/jpeg")},
        format="multipart",
    )
    api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr2.jpg", _jpeg_bytes(), content_type="image/jpeg")},
        format="multipart",
    )
    assert LoginQrAsset.objects.filter(order=order).count() == 2
    assert LoginQrAsset.objects.filter(order=order, is_active=True).count() == 1


@pytest.mark.django_db
def test_upload_qr_seller_forbidden(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=seller)
    resp = api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr.jpg", _jpeg_bytes(), content_type="image/jpeg")},
        format="multipart",
    )
    # Domain: only buyer may upload (403 via DomainError.forbidden)
    assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_upload_qr_wrong_status(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)  # PAID, not LOGIN_PUSHED
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr.jpg", _jpeg_bytes(), content_type="image/jpeg")},
        format="multipart",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_upload_qr_invalid_file_type(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr.txt", b"not an image", content_type="text/plain")},
        format="multipart",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_upload_qr_missing_file(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {},
        format="multipart",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ── Order detail includes QR URL ───────────────────────────────────


@pytest.mark.django_db
def test_order_detail_includes_qr_url(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    api_client.post(
        reverse("order-login-qr", args=[order.id]),
        {"image": SimpleUploadedFile("qr.jpg", _jpeg_bytes(), content_type="image/jpeg")},
        format="multipart",
    )
    resp = api_client.get(reverse("order-detail", args=[order.id]))
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["login_qr_url"] is not None


@pytest.mark.django_db
def test_order_detail_qr_url_none_without_upload(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    api_client.force_authenticate(user=buyer)
    resp = api_client.get(reverse("order-detail", args=[order.id]))
    assert resp.json()["login_qr_url"] is None
