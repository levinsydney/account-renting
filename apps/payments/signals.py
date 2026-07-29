"""Custom Django signals for Payment/Disbursement lifecycle events."""

from django.dispatch import Signal

disbursement_executed = Signal()
