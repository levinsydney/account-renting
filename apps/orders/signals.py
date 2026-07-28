"""Custom Django signals for Order lifecycle events."""

from django.dispatch import Signal

order_paid = Signal()
order_completed = Signal()
order_cancelled = Signal()
order_force_cancelled = Signal()
