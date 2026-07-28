"""Order: buyer rental of one Listing through a lifecycle."""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from common.models import LifecycleModel


class Order(LifecycleModel):

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    listing = models.ForeignKey(
        "listings.Listing",
        on_delete=models.PROTECT,
        related_name="orders",
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders_as_buyer",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders_as_seller",
    )
    # Snapshots at place time (listing prices may change later)
    rent = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    deposit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    rental_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # Pricing snapshots at place time (offering rates may change later)
    commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    commission_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    handling_fee_rate = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    handling_fee_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    # Filled in later tickets (pay / confirm / complete)
    paid_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    buyer_confirmed_at = models.DateTimeField(null=True, blank=True)
    seller_confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Order #{self.pk} ({self.status})"

    @transaction.atomic
    def mark_as_paid(self) -> "Order":
        """Transition pending order -> paid.

        Idempotent if order is already paid, active, or completed.
        """
        from apps.orders.errors import OrderPayError
        from apps.orders.signals import order_paid

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status in (
            Order.Status.PAID,
            Order.Status.ACTIVE,
            Order.Status.COMPLETED,
        ):
            self.refresh_from_db()
            return self

        if order.status != Order.Status.PENDING:
            raise OrderPayError(f"Cannot mark order paid from status={order.status}.")

        from apps.listings.models import Listing
        listing = Listing.objects.select_for_update().get(pk=order.listing_id)
        if listing.status == Listing.Status.RENTED:
            raise OrderPayError("Listing is already rented.")
        if listing.status != Listing.Status.ACTIVE:
            raise OrderPayError("Listing is not available for payment.")

        now = timezone.now()

        order.status = Order.Status.PAID
        order.paid_at = now
        order.ends_at = now + timedelta(days=order.rental_days)
        order.save(update_fields=["status", "paid_at", "ends_at", "updated_at"])

        self.refresh_from_db()
        order_paid.send(sender=self.__class__, order=self)
        return self

    @transaction.atomic
    def confirm_login(self, actor: AbstractBaseUser) -> "Order":
        """Record actor's login confirm; set active when both parties have confirmed."""
        from apps.orders.errors import OrderConfirmLoginError

        order = Order.objects.select_for_update().get(pk=self.pk)

        is_buyer = actor.pk == order.buyer_id
        is_seller = actor.pk == order.seller_id
        if not is_buyer and not is_seller:
            raise OrderConfirmLoginError("Not a participant on this order.", forbidden=True)

        if order.status == Order.Status.ACTIVE:
            self.refresh_from_db()
            return self

        if order.status != Order.Status.PAID:
            raise OrderConfirmLoginError("Login can only be confirmed on paid orders.")

        now = timezone.now()
        update_fields = ["updated_at"]

        if is_buyer:
            if order.buyer_confirmed_at is None:
                order.buyer_confirmed_at = now
                update_fields.append("buyer_confirmed_at")
        else:
            if order.seller_confirmed_at is None:
                order.seller_confirmed_at = now
                update_fields.append("seller_confirmed_at")

        if order.buyer_confirmed_at and order.seller_confirmed_at:
            order.status = Order.Status.ACTIVE
            update_fields.append("status")

        order.save(update_fields=update_fields)
        self.refresh_from_db()
        return self

    @transaction.atomic
    def complete(self) -> "Order":
        """If paid/active and ends_at <= now, mark completed."""
        from apps.orders.signals import order_completed

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status not in (Order.Status.PAID, Order.Status.ACTIVE):
            self.refresh_from_db()
            return self

        if order.ends_at is None or order.ends_at > timezone.now():
            self.refresh_from_db()
            return self

        order.status = Order.Status.COMPLETED
        order.save(update_fields=["status", "updated_at"])
        self.refresh_from_db()
        order_completed.send(sender=self.__class__, order=self)
        return self

    @transaction.atomic
    def cancel(self, actor: AbstractBaseUser) -> "Order":
        """Buyer cancels pending order."""
        from apps.orders.errors import OrderCancelError
        from apps.orders.signals import order_cancelled

        order = Order.objects.select_for_update().get(pk=self.pk)

        if order.buyer_id != actor.pk:
            raise OrderCancelError("Only the buyer can cancel this order.", forbidden=True)
        if order.status != Order.Status.PENDING:
            raise OrderCancelError("Only pending orders can be cancelled by the buyer.")

        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        self.refresh_from_db()
        order_cancelled.send(sender=self.__class__, order=self)
        return self

    @transaction.atomic
    def force_cancel(self) -> "Order":
        """Manager force-cancels paid or active order."""
        from apps.orders.errors import OrderForceCancelError
        from apps.orders.signals import order_force_cancelled

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status not in (Order.Status.PAID, Order.Status.ACTIVE):
            raise OrderForceCancelError(
                "Only paid or active orders can be force-cancelled."
            )

        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        self.refresh_from_db()
        order_force_cancelled.send(sender=self.__class__, order=self)
        return self


