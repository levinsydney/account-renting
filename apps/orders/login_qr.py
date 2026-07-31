"""Attach login QR images to an Order (LoginQrAsset).

HTTP adapters only pass order, actor, and file — policy lives here.
"""

from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.orders.errors import OrderTransitionError
from apps.orders.models import LoginQrAsset, Order

_MAX_QR_SIZE = 5 * 1024 * 1024  # 5 MB
_QR_MAGIC_BYTES = (
    b"\xff\xd8\xff",  # JPEG
    b"\x89PNG",  # PNG
    b"RIFF",  # WebP (RIFF....WEBP)
)


@transaction.atomic
def attach_login_qr(
    *,
    order: Order,
    actor: AbstractBaseUser,
    image: UploadedFile | None,
) -> LoginQrAsset:
    """Buyer uploads (or replaces) the active login QR on a login_pushed order.

    Deactivates any previous active QR for the order. Validates size and
    magic bytes (JPEG / PNG / WebP).
    """
    if order.buyer_id != actor.pk:
        raise OrderTransitionError(
            "Only the buyer can upload a login QR.",
            forbidden=True,
        )

    if order.status != Order.Status.LOGIN_PUSHED:
        raise OrderTransitionError(
            "QR can only be uploaded on login_pushed orders.",
            field="detail",
        )

    if image is None:
        raise OrderTransitionError("Image file is required.", field="image")

    size = getattr(image, "size", None)
    if size is not None and size > _MAX_QR_SIZE:
        raise OrderTransitionError(
            "Image must be 5MB or smaller.",
            field="image",
        )

    header = image.read(16)
    image.seek(0)
    if not any(header.startswith(magic) for magic in _QR_MAGIC_BYTES):
        raise OrderTransitionError(
            "File is not a valid JPEG, PNG, or WebP image.",
            field="image",
        )

    order.login_qr_assets.filter(is_active=True).update(is_active=False)

    return LoginQrAsset.objects.create(
        order=order,
        image=image,
        uploaded_by=actor,
        is_active=True,
    )
