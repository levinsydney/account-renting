"""Domain errors for orders app."""

from common.errors import DomainError


class OrderValidationError(DomainError):
    pass


class OrderPayError(DomainError):
    pass


class OrderConfirmLoginError(DomainError):
    pass


class OrderCancelError(DomainError):
    pass


class OrderForceCancelError(DomainError):
    pass


class OrderTransitionError(DomainError):
    """Raised when an Order lifecycle transition is invalid."""
    pass
