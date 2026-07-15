"""Payment attempts and money-out disbursements."""

from decimal import Decimal

from django.conf import settings
from django.db import models


class Payment(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    provider = models.CharField(max_length=32, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=8, default="CNY")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.CREATED,
        db_index=True,
    )
    external_id = models.CharField(max_length=128, blank=True, db_index=True)
    client_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    succeeded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "external_id"],
                condition=~models.Q(external_id=""),
                name="payments_unique_provider_external_id",
            ),
        ]

    def __str__(self) -> str:
        return f"Payment #{self.pk} {self.provider} {self.status}"

    @property
    def pay_total(self) -> Decimal:
        return self.amount


class Disbursement(models.Model):
    """Money-out intent; Manager must approve before execute (Phase B)."""

    class Type(models.TextChoices):
        DEPOSIT_REFUND = "deposit_refund", "Deposit refund"
        SELLER_PAYOUT = "seller_payout", "Seller payout"
        FULL_REFUND = "full_refund", "Full refund (rent + deposit)"

    class State(models.TextChoices):
        PENDING_APPROVAL = "pending_approval", "Pending approval"
        APPROVED = "approved", "Approved"
        EXECUTED = "executed", "Executed"
        FAILED = "failed", "Failed"
        REJECTED = "rejected", "Rejected"

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="disbursements",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="disbursements",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="disbursements",
        help_text="Recipient (buyer for refunds, seller for payout).",
    )
    type = models.CharField(max_length=32, choices=Type.choices, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=8, default="CNY")
    state = models.CharField(
        max_length=32,
        choices=State.choices,
        default=State.PENDING_APPROVAL,
        db_index=True,
    )
    notes = models.CharField(max_length=255, blank=True)
    rejection_reason = models.CharField(max_length=255, blank=True)
    external_refund_id = models.CharField(max_length=128, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    executed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="payments_disbursement_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["order", "type"],
                name="payments_disbursement_unique_order_type",
            ),
        ]
        indexes = [
            models.Index(fields=["state", "type"]),
        ]

    def __str__(self) -> str:
        return f"Disbursement #{self.pk} {self.type} {self.state} {self.amount}"
