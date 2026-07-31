"""Order deadline policy: durations, due-sets, and enforcement.

Hybrid timers (ADR 0010):
  - Active deadlines: Celery tasks call the ``enforce_*`` functions here.
  - Passive completion: check-on-read + ``enforce_completion_deadlines`` /
    ``complete_expired_orders`` management command.

All timeout numbers live here so call sites do not invent their own.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.orders.models import Order

# ── Durations (single source of truth) ─────────────────────────────

# Seller must acknowledge paid orders within this window (from paid_at).
SELLER_ACK_TIMEOUT = timedelta(minutes=30)

# Dual-login window after pay; persisted as Order.login_deadline_at.
LOGIN_CONFIRM_TIMEOUT = timedelta(hours=1)

# After one party confirms login, the other is auto-confirmed after this.
AUTO_CONFIRM_TIMEOUT = timedelta(minutes=15)

# Asset verification window before auto start_rental.
ASSET_VERIFICATION_TIMEOUT = timedelta(minutes=10)

# Listing exclusive hold while order is pending payment.
RESERVATION_TIMEOUT = timedelta(minutes=15)


# ── Timestamp helpers (used when entering a phase) ─────────────────


def compute_login_deadline_at(*, paid_at: datetime) -> datetime:
    """login_deadline_at for dual-confirm / login stuck (not seller-ack)."""
    return paid_at + LOGIN_CONFIRM_TIMEOUT


def compute_ends_at(*, paid_at: datetime, rental_days: int) -> datetime:
    return paid_at + timedelta(days=rental_days)


def compute_reservation_expires_at(*, now: datetime | None = None) -> datetime:
    if now is None:
        now = timezone.now()
    return now + RESERVATION_TIMEOUT


# ── Due querysets (who is overdue) ─────────────────────────────────


def _now(now: datetime | None) -> datetime:
    return now if now is not None else timezone.now()


def orders_due_seller_ack(*, now: datetime | None = None) -> QuerySet[Order]:
    """paid orders whose seller-ack window (paid_at + SELLER_ACK_TIMEOUT) elapsed."""
    cutoff = _now(now) - SELLER_ACK_TIMEOUT
    return Order.objects.filter(
        status=Order.Status.PAID,
        paid_at__lt=cutoff,
    )


def orders_due_login_deadline(*, now: datetime | None = None) -> QuerySet[Order]:
    """login_pushed orders past Order.login_deadline_at."""
    return Order.objects.filter(
        status=Order.Status.LOGIN_PUSHED,
        login_deadline_at__lt=_now(now),
    )


def orders_due_auto_confirm(*, now: datetime | None = None) -> QuerySet[Order]:
    """login_pushed with exactly one party confirmed longer than AUTO_CONFIRM_TIMEOUT."""
    cutoff = _now(now) - AUTO_CONFIRM_TIMEOUT
    return (
        Order.objects.filter(status=Order.Status.LOGIN_PUSHED)
        .filter(
            Q(buyer_confirmed_at__isnull=False, seller_confirmed_at__isnull=True)
            | Q(buyer_confirmed_at__isnull=True, seller_confirmed_at__isnull=False),
        )
        .filter(
            Q(buyer_confirmed_at__lt=cutoff) | Q(seller_confirmed_at__lt=cutoff),
        )
    )


def orders_due_asset_verification(*, now: datetime | None = None) -> QuerySet[Order]:
    cutoff = _now(now) - ASSET_VERIFICATION_TIMEOUT
    return Order.objects.filter(
        status=Order.Status.ASSET_VERIFICATION,
        asset_verification_started_at__lt=cutoff,
    )


def orders_due_completion(*, now: datetime | None = None) -> QuerySet[Order]:
    """Passive rental end: paid or active_rental with ends_at <= now."""
    return Order.objects.filter(
        status__in=(Order.Status.PAID, Order.Status.ACTIVE_RENTAL),
        ends_at__lte=_now(now),
    )


def expired_reservations(*, now: datetime | None = None):
    from apps.listings.models import ListingReservation

    return ListingReservation.objects.filter(expires_at__lt=_now(now))


# ── Enforcement (tasks / management command adapters call these) ───


@transaction.atomic
def enforce_seller_ack_deadlines(*, now: datetime | None = None) -> int:
    """Auto-cancel overdue paid orders (seller_fault) and flag seller no-show."""
    from apps.users.models import UserProfile

    count = 0
    due = orders_due_seller_ack(now=now).select_for_update()
    for order in due:
        order.force_cancel("seller_fault")
        profile, _ = UserProfile.objects.get_or_create(user_id=order.seller_id)
        if not profile.is_flagged:
            profile.is_flagged = True
            profile.save(update_fields=["is_flagged", "updated_at"])
        count += 1
    return count


@transaction.atomic
def enforce_login_deadlines(*, now: datetime | None = None) -> int:
    """Auto-cancel login_pushed orders past login_deadline_at (mutual_agree)."""
    count = 0
    due = orders_due_login_deadline(now=now).select_for_update()
    for order in due:
        order.force_cancel("mutual_agree")
        count += 1
    return count


@transaction.atomic
def enforce_auto_confirms(*, now: datetime | None = None) -> int:
    """Auto-confirm the silent party after AUTO_CONFIRM_TIMEOUT."""
    count = 0
    due = orders_due_auto_confirm(now=now).select_for_update()
    for order in due:
        if order.buyer_confirmed_at is None:
            order.confirm_login(order.buyer)
        elif order.seller_confirmed_at is None:
            order.confirm_login(order.seller)
        count += 1
    return count


@transaction.atomic
def enforce_asset_verification_expiry(*, now: datetime | None = None) -> int:
    """Start rental when asset verification window elapsed."""
    count = 0
    due = orders_due_asset_verification(now=now).select_for_update()
    for order in due:
        order.start_rental()
        count += 1
    return count


@transaction.atomic
def enforce_completion_deadlines(*, now: datetime | None = None) -> int:
    """Bulk-complete due paid/active_rental orders (passive timer)."""
    count = 0
    due = orders_due_completion(now=now).select_for_update()
    for order in due:
        order.complete()
        count += 1
    return count


@transaction.atomic
def enforce_expired_reservations(*, now: datetime | None = None) -> int:
    """Cancel pending orders whose listing reservation has expired."""
    cancelled = 0
    expired = list(expired_reservations(now=now).select_for_update())
    for reservation in expired:
        pending = Order.objects.filter(
            listing_id=reservation.listing_id,
            buyer_id=reservation.buyer_id,
            status=Order.Status.PENDING,
        )
        for order in pending:
            order.cancel(order.buyer)
            cancelled += 1
        from apps.listings.models import ListingReservation

        ListingReservation.objects.filter(pk=reservation.pk).delete()
    return cancelled
