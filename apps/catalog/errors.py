"""Domain errors for catalog (matrix, publish schema)."""

from common.errors import DomainError


class CatalogValidationError(DomainError):
    """Offering resolve or publish-schema validation failure."""
