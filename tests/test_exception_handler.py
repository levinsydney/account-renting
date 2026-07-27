"""Domain-error → HTTP translation (error-seam refactor).

Seam: the `domain_exception_handler` function. These tests drive the new
`DomainError` base and the single translation site; the existing HTTP suite
(test_orders*, test_payments*, ...) remains the spec for the view refactor.
"""

from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from common.errors import DomainError
from common.exception_handler import domain_exception_handler


def test_forbidden_domain_error_returns_403() -> None:
    exc = DomainError("no", forbidden=True)
    response = domain_exception_handler(exc, {})
    assert isinstance(response, Response)
    assert response.status_code == 403
    assert response.data == {"detail": "no"}


def test_default_domain_error_returns_400_detail_list() -> None:
    exc = DomainError("no")
    response = domain_exception_handler(exc, {})
    assert isinstance(response, Response)
    assert response.status_code == 400
    assert response.data == {"detail": ["no"]}


def test_field_domain_error_returns_400_under_field() -> None:
    exc = DomainError("bad", field="listing_id")
    response = domain_exception_handler(exc, {})
    assert isinstance(response, Response)
    assert response.status_code == 400
    assert response.data == {"listing_id": ["bad"]}


def test_non_domain_error_falls_through_to_drf_default() -> None:
    # Characterization: DRF's own exceptions must still get default handling.
    response = domain_exception_handler(PermissionDenied("nope"), {})
    assert isinstance(response, Response)
    assert response.status_code == 403
