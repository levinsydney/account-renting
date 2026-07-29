"""Celery tasks for active order deadline timers (Phase C ticket 05).

Thin orchestration: query for due orders, call model methods.
Business logic stays in the model layer.
"""

from datetime import timedelta

from celery import shared_task
from django.db.models import F, Q
from django.utils import timezone

from apps.orders.models import Order


@shared_task
def process_seller_ack_deadlines() -> int:
    """Auto-cancel paid orders where seller hasn't acknowledged within 30 min.

    Returns count of orders cancelled.
    """
    now = timezone.now()
    deadline = now - timedelta(minutes=30)
    due = Order.objects.select_for_update().filter(
        status=Order.Status.PAID,
        paid_at__lt=deadline,
    )
    count = 0
    for order in due:
        order.force_cancel("seller_fault")
        count += 1
    return count


@shared_task
def process_login_deadlines() -> int:
    """Auto-cancel login_pushed orders past the login deadline (1h after payment).

    Returns count of orders cancelled.
    """
    now = timezone.now()
    due = Order.objects.select_for_update().filter(
        status=Order.Status.LOGIN_PUSHED,
        login_deadline_at__lt=now,
    )
    count = 0
    for order in due:
        order.force_cancel("mutual_agree")
        count += 1
    return count


@shared_task
def process_auto_confirms() -> int:
    """Auto-confirm the silent party on login_pushed orders after 15 min.

    If only one party has confirmed login and 15 minutes have passed,
    auto-confirm the other party → transitions to asset_verification.
    Returns count of orders auto-confirmed.
    """
    now = timezone.now()
    deadline = now - timedelta(minutes=15)

    # Orders where exactly one party has confirmed and the deadline passed
    due = Order.objects.select_for_update().filter(
        status=Order.Status.LOGIN_PUSHED,
    ).filter(
        Q(buyer_confirmed_at__isnull=False, seller_confirmed_at__isnull=True)
        | Q(buyer_confirmed_at__isnull=True, seller_confirmed_at__isnull=False),
    ).filter(
        Q(buyer_confirmed_at__lt=deadline) | Q(seller_confirmed_at__lt=deadline),
    )

    count = 0
    for order in due:
        if order.buyer_confirmed_at is None:
            order.confirm_login(order.buyer)
        elif order.seller_confirmed_at is None:
            order.confirm_login(order.seller)
        count += 1
    return count


@shared_task
def process_asset_verification_expiry() -> int:
    """Start rental for asset_verification orders past the 10-min verification window.

    Returns count of orders transitioned to active_rental.
    """
    now = timezone.now()
    deadline = now - timedelta(minutes=10)
    due = Order.objects.select_for_update().filter(
        status=Order.Status.ASSET_VERIFICATION,
        asset_verification_started_at__lt=deadline,
    )
    count = 0
    for order in due:
        order.start_rental()
        count += 1
    return count
