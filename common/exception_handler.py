"""Single translation site: DomainError → HTTP response.

Non-DomainError exceptions fall through to DRF's default handler.
"""

from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

from common.errors import DomainError


def domain_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        if exc.forbidden:
            return Response({"detail": exc.message}, status=403)
        field = exc.field or "detail"
        return Response({field: [exc.message]}, status=400)
    return drf_default_handler(exc, context)
