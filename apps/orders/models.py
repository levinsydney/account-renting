"""Order: buyer rental of one Listing through a lifecycle."""

from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from common.models import LifecycleModel, TimeStampedModel


class Order(LifecycleModel):

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        LOGIN_PUSHED = "login_pushed", "Login pushed"
        ASSET_VERIFICATION = "asset_verification", "Asset verification"
        ACTIVE_RENTAL = "active_rental", "Active rental"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        REFUNDED = "refunded", "Refunded"

    class ForceCancelReason(models.TextChoices):
        BUYER_FAULT = "buyer_fault", "Buyer fault"
        SELLER_FAULT = "seller_fault", "Seller fault"
        MUTUAL_AGREE = "mutual_agree", "Mutual agreement"
        PLATFORM_ERROR = "platform_error", "Platform error"
        SAFETY_FRAUD = "safety_fraud", "Safety / fraud"
        OTHER = "other", "Other"

    class CancelSource(models.TextChoices):
        """Why a pending Order was cancelled (signal kwargs, not a DB column)."""

        BUYER = "buyer", "Buyer"
        SUPERSEDED = "superseded", "Superseded"
        HOLD_EXPIRED = "hold_expired", "Hold expired"

    # Statuses that count as "post-payment active" for force-cancel eligibility
    _FORCE_CANCELLABLE = (
        Status.PAID,
        Status.LOGIN_PUSHED,
        Status.ASSET_VERIFICATION,
        Status.ACTIVE_RENTAL,
    )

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
    # Lifecycle timestamps
    paid_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    seller_acked_at = models.DateTimeField(null=True, blank=True)
    buyer_confirmed_at = models.DateTimeField(null=True, blank=True)
    seller_confirmed_at = models.DateTimeField(null=True, blank=True)
    asset_verification_started_at = models.DateTimeField(null=True, blank=True)
    login_deadline_at = models.DateTimeField(null=True, blank=True)
    force_cancel_reason = models.CharField(
        max_length=32, blank=True, choices=ForceCancelReason.choices
    )
    refunded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Order #{self.pk} ({self.status})"

    @property
    def is_login_stuck(self) -> bool:
        """Computed: login_pushed past login_deadline_at (not a persisted status)."""
        if self.status != Order.Status.LOGIN_PUSHED:
            return False
        if self.login_deadline_at is None:
            return False
        return timezone.now() > self.login_deadline_at

    # ── Transitions ─────────────────────────────────────────────────

    @transaction.atomic
    def mark_as_paid(self) -> "Order":
        """Transition pending order -> paid.

        Sets ends_at and login_deadline_at from deadline_policy
        (login window — not the seller-ack timeout).
        Idempotent if order is already past payment.
        """
        from apps.orders.deadline_policy import (
            compute_ends_at,
            compute_login_deadline_at,
        )
        from apps.orders.errors import OrderPayError
        from apps.orders.signals import order_paid

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status != Order.Status.PENDING:
            if order.status in (
                Order.Status.PAID,
                Order.Status.LOGIN_PUSHED,
                Order.Status.ASSET_VERIFICATION,
                Order.Status.ACTIVE_RENTAL,
                Order.Status.COMPLETED,
            ):
                self.refresh_from_db()
                return self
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
        order.ends_at = compute_ends_at(paid_at=now, rental_days=order.rental_days)
        order.login_deadline_at = compute_login_deadline_at(paid_at=now)
        order.save(update_fields=["status", "paid_at", "ends_at", "login_deadline_at", "updated_at"])

        self.refresh_from_db()
        order_paid.send(sender=self.__class__, order=self)
        return self

    @transaction.atomic
    def acknowledge_seller(self, actor: AbstractBaseUser) -> "Order":
        """Seller acknowledges after buyer pays: paid -> login_pushed."""
        from apps.orders.errors import OrderConfirmLoginError
        from apps.orders.signals import order_seller_acked

        order = Order.objects.select_for_update().get(pk=self.pk)

        if order.seller_id != actor.pk:
            raise OrderConfirmLoginError(
                "Only the seller can acknowledge this order.", forbidden=True
            )

        if order.status == Order.Status.LOGIN_PUSHED:
            self.refresh_from_db()
            return self

        if order.status != Order.Status.PAID:
            raise OrderConfirmLoginError(
                "Seller can only acknowledge paid orders."
            )

        now = timezone.now()
        order.status = Order.Status.LOGIN_PUSHED
        order.seller_acked_at = now
        order.save(update_fields=["status", "seller_acked_at", "updated_at"])
        self.refresh_from_db()

        order_seller_acked.send(sender=self.__class__, order=self)
        return self

    @transaction.atomic
    def confirm_login(self, actor: AbstractBaseUser) -> "Order":
        """Record actor's login confirm.

        Entry: login_pushed. On dual confirm -> asset_verification.
        Idempotent if already past login confirmation.
        """
        from apps.orders.errors import OrderConfirmLoginError
        from apps.orders.signals import order_asset_verification_started

        order = Order.objects.select_for_update().get(pk=self.pk)

        is_buyer = actor.pk == order.buyer_id
        is_seller = actor.pk == order.seller_id
        if not is_buyer and not is_seller:
            raise OrderConfirmLoginError("Not a participant on this order.", forbidden=True)

        if order.status in (Order.Status.ASSET_VERIFICATION, Order.Status.ACTIVE_RENTAL):
            self.refresh_from_db()
            return self

        if order.status != Order.Status.LOGIN_PUSHED:
            raise OrderConfirmLoginError(
                "Login can only be confirmed on login_pushed orders."
            )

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
            order.status = Order.Status.ASSET_VERIFICATION
            order.asset_verification_started_at = now
            update_fields.extend(["status", "asset_verification_started_at"])
            order.save(update_fields=update_fields)
            self.refresh_from_db()
            order_asset_verification_started.send(sender=self.__class__, order=self)
            return self

        order.save(update_fields=update_fields)
        self.refresh_from_db()
        return self

    @transaction.atomic
    def start_rental(self) -> "Order":
        """asset_verification -> active_rental. System (timer) or Manager."""
        from apps.orders.errors import OrderTransitionError

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status == Order.Status.ACTIVE_RENTAL:
            self.refresh_from_db()
            return self

        if order.status != Order.Status.ASSET_VERIFICATION:
            raise OrderTransitionError(
                f"Cannot start rental from status={order.status}."
            )

        order.status = Order.Status.ACTIVE_RENTAL
        order.save(update_fields=["status", "updated_at"])
        self.refresh_from_db()
        return self

    @transaction.atomic
    def report_asset_mismatch(self, actor: AbstractBaseUser) -> "Order":
        """Buyer reports account mismatch during verification.

        asset_verification -> cancelled. Triggers full refund via
        order_force_cancelled signal (same money path as Manager force-cancel).
        """
        from apps.orders.errors import OrderTransitionError
        from apps.orders.signals import order_force_cancelled

        order = Order.objects.select_for_update().get(pk=self.pk)

        if order.buyer_id != actor.pk:
            raise OrderTransitionError(
                "Only the buyer can report an asset mismatch.", forbidden=True
            )

        if order.status != Order.Status.ASSET_VERIFICATION:
            raise OrderTransitionError(
                "Asset mismatch can only be reported during asset verification."
            )

        from apps.orders.settlement_recipes import (
            settlement_recipe_for_force_cancel_reason,
        )

        reason = Order.ForceCancelReason.SELLER_FAULT.value
        recipe = settlement_recipe_for_force_cancel_reason(reason)
        order.status = Order.Status.CANCELLED
        order.force_cancel_reason = reason
        order.save(update_fields=["status", "force_cancel_reason", "updated_at"])
        self.refresh_from_db()
        order_force_cancelled.send(
            sender=self.__class__,
            order=self,
            reason=reason,
            recipe=recipe,
        )
        return self

    @transaction.atomic
    def complete(self) -> "Order":
        """If paid/active_rental and ends_at <= now, mark completed."""
        from apps.orders.signals import order_completed

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status not in (Order.Status.PAID, Order.Status.ACTIVE_RENTAL):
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
        order_cancelled.send(
            sender=self.__class__,
            order=self,
            source=Order.CancelSource.BUYER,
        )
        return self

    @transaction.atomic
    def cancel_superseded(self) -> "Order":
        """System: pending cancelled because another Order on the Listing paid."""
        return self._system_cancel_pending(source=Order.CancelSource.SUPERSEDED)

    @transaction.atomic
    def cancel_hold_expired(self) -> "Order":
        """System: pending cancelled because ListingReservation timed out."""
        return self._system_cancel_pending(source=Order.CancelSource.HOLD_EXPIRED)

    @transaction.atomic
    def _system_cancel_pending(self, *, source: str) -> "Order":
        from apps.orders.errors import OrderCancelError
        from apps.orders.signals import order_cancelled

        if source not in Order.CancelSource.values:
            raise OrderCancelError(f"Invalid cancel source: {source}.")

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status != Order.Status.PENDING:
            raise OrderCancelError(
                f"Cannot system-cancel order in status={order.status}."
            )
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        self.refresh_from_db()
        order_cancelled.send(
            sender=self.__class__,
            order=self,
            source=source,
        )
        return self

    @transaction.atomic
    def force_cancel(self, reason: str) -> "Order":
        """Manager force-cancels a post-payment order with a reason.

        Reason is blame (audit). Money path is the settlement *recipe*
        mapped from reason (see settlement_recipes); Settlement never
        re-interprets ForceCancelReason.
        """
        from apps.orders.errors import OrderForceCancelError
        from apps.orders.settlement_recipes import (
            settlement_recipe_for_force_cancel_reason,
        )
        from apps.orders.signals import order_force_cancelled

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status not in self._FORCE_CANCELLABLE:
            raise OrderForceCancelError(
                f"Cannot force-cancel order in status={order.status}."
            )

        valid_reasons = {r.value for r in Order.ForceCancelReason}
        if reason not in valid_reasons:
            raise OrderForceCancelError(f"Invalid force-cancel reason: {reason}.")
        if reason == Order.ForceCancelReason.OTHER.value:
            raise OrderForceCancelError(
                "Reason 'other' is not allowed for force-cancel."
            )

        recipe = settlement_recipe_for_force_cancel_reason(reason)

        order.status = Order.Status.CANCELLED
        order.force_cancel_reason = reason
        order.save(update_fields=["status", "force_cancel_reason", "updated_at"])
        self.refresh_from_db()

        # safety_fraud: flag both parties (Phase C: audit note only)
        if reason == Order.ForceCancelReason.SAFETY_FRAUD.value:
            from apps.users.models import UserProfile
            for user_id in (order.buyer_id, order.seller_id):
                profile, _ = UserProfile.objects.get_or_create(user_id=user_id)
                profile.is_flagged = True
                profile.save(update_fields=["is_flagged", "updated_at"])

        order_force_cancelled.send(
            sender=self.__class__,
            order=self,
            reason=reason,
            recipe=recipe,
        )
        return self

    @transaction.atomic
    def mark_refunded(self) -> "Order":
        """completed/cancelled -> refunded. Sets refunded_at.

        Called by the disbursement_executed receiver after all buyer-bound
        disbursements are executed. Idempotent if already refunded.
        """
        from apps.orders.errors import OrderTransitionError
        from apps.orders.signals import order_refunded

        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status == Order.Status.REFUNDED:
            self.refresh_from_db()
            return self

        if order.status not in (Order.Status.COMPLETED, Order.Status.CANCELLED):
            raise OrderTransitionError(
                f"Cannot mark order refunded from status={order.status}."
            )

        order.status = Order.Status.REFUNDED
        order.refunded_at = timezone.now()
        order.save(update_fields=["status", "refunded_at", "updated_at"])
        self.refresh_from_db()
        order_refunded.send(sender=self.__class__, order=self)
        return self


def _qr_upload_path(instance: "LoginQrAsset", filename: str) -> str:
    return f"login_qr/order_{instance.order_id}/{filename}"


class LoginQrAsset(TimeStampedModel):
    """Order-scoped QR code image uploaded by buyer for seller to scan."""

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="login_qr_assets",
    )
    image = models.FileField(upload_to=_qr_upload_path)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="login_qr_uploads",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"LoginQrAsset #{self.pk} (order={self.order_id}, active={self.is_active})"
