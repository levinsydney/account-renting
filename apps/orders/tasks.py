"""Celery adapters for active order deadline timers (Phase C / ADR 0010).

Thin: each task delegates to ``apps.orders.deadline_policy``. Durations and
due-set logic live there — not in this file.
"""

from celery import shared_task

from apps.orders import deadline_policy


@shared_task
def process_seller_ack_deadlines() -> int:
    """Auto-cancel paid orders past seller-ack window; flag seller no-show."""
    return deadline_policy.enforce_seller_ack_deadlines()


@shared_task
def process_login_deadlines() -> int:
    """Auto-cancel login_pushed orders past login_deadline_at."""
    return deadline_policy.enforce_login_deadlines()


@shared_task
def process_auto_confirms() -> int:
    """Auto-confirm silent party after one-sided login confirm timeout."""
    return deadline_policy.enforce_auto_confirms()


@shared_task
def process_asset_verification_expiry() -> int:
    """Start rental when asset verification window elapsed."""
    return deadline_policy.enforce_asset_verification_expiry()


@shared_task
def process_expired_reservations() -> int:
    """Cancel pending orders whose listing reservation expired."""
    return deadline_policy.enforce_expired_reservations()
