"""Domain error base for service-layer policy errors.

Translated to HTTP once by ``common.exception_handler``; service modules raise
``DomainError`` (or a thin subclass) and stay free of HTTP concerns.
"""


class DomainError(Exception):
    """Service-layer policy error carrying how it should map to HTTP."""

    def __init__(
        self,
        message: str,
        *,
        forbidden: bool = False,
        field: str | None = None,
    ) -> None:
        self.message = message
        self.forbidden = forbidden
        self.field = field
        super().__init__(message)
