"""Custom Django signals for Order lifecycle events."""

from django.dispatch import Signal

order_paid = Signal()
order_seller_acked = Signal()
order_asset_verification_started = Signal()
order_completed = Signal()
# Required kwargs: order, source ∈ Order.CancelSource (buyer|superseded|hold_expired)
order_cancelled = Signal()
order_force_cancelled = Signal()
order_refunded = Signal()
