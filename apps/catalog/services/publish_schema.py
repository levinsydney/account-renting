"""Effective publish schema merge and attribute validation."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from apps.catalog.models import Offering
from apps.listings.services.create import ListingValidationError

_ALLOWED_TYPES = frozenset({"string", "text", "integer", "decimal", "boolean", "enum"})


def _as_field_list(raw: Any) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for item in raw:
        if isinstance(item, dict) and item.get("key"):
            out.append(item)
    return out


def _merge_field_lists(*layers: list[dict]) -> list[dict]:
    """Later layers win on same key; order follows first-seen then overrides update in place order."""
    by_key: dict[str, dict] = {}
    order: list[str] = []
    for layer in layers:
        for field in layer:
            key = str(field["key"])
            if key not in by_key:
                order.append(key)
            # shallow merge so override can patch individual props
            merged = {**by_key.get(key, {}), **field, "key": key}
            by_key[key] = merged
    return [by_key[k] for k in order]


def effective_listing_schema(offering: Offering) -> list[dict]:
    """Compose ServiceType base ⊕ Game ⊕ Offering override (last wins)."""
    st_schema = _as_field_list(offering.service_type.listing_schema)
    game_schema = _as_field_list(offering.game.listing_schema)
    override = _as_field_list(offering.listing_schema_override)
    return _merge_field_lists(st_schema, game_schema, override)


def validate_listing_attributes(
    attributes: dict | None,
    schema: list[dict],
) -> dict:
    """Validate and coerce attributes against schema. Unknown keys rejected."""
    attrs = dict(attributes or {})
    if not isinstance(attrs, dict):
        raise ListingValidationError(
            "attributes must be an object.", field="attributes"
        )

    schema_keys = {str(f["key"]) for f in schema}
    for key in attrs:
        if key not in schema_keys:
            raise ListingValidationError(
                f"Unknown attribute '{key}'.",
                field=f"attributes.{key}",
            )

    cleaned: dict[str, Any] = {}
    for field in schema:
        key = str(field["key"])
        required = bool(field.get("required"))
        ftype = str(field.get("type") or "string")
        if ftype not in _ALLOWED_TYPES:
            ftype = "string"

        if key not in attrs or attrs[key] is None:
            if required:
                raise ListingValidationError(
                    f"{field.get('label', key)} is required.",
                    field=f"attributes.{key}",
                )
            continue

        raw = attrs[key]
        try:
            value = _coerce_value(raw, ftype, field)
        except ListingValidationError as exc:
            # re-raise with field path if not already
            if exc.field is None:
                raise ListingValidationError(exc.message, field=f"attributes.{key}") from exc
            raise

        cleaned[key] = value

    return cleaned


def _coerce_value(raw: Any, ftype: str, field: dict) -> Any:
    key = field["key"]
    label = field.get("label", key)

    if ftype in ("string", "text"):
        if not isinstance(raw, str):
            raise ListingValidationError(
                f"{label} must be a string.", field=f"attributes.{key}"
            )
        if "min" in field and len(raw) < int(field["min"]):
            raise ListingValidationError(
                f"{label} is too short.", field=f"attributes.{key}"
            )
        if "max" in field and len(raw) > int(field["max"]):
            raise ListingValidationError(
                f"{label} is too long.", field=f"attributes.{key}"
            )
        return raw

    if ftype == "boolean":
        if not isinstance(raw, bool):
            raise ListingValidationError(
                f"{label} must be a boolean.", field=f"attributes.{key}"
            )
        return raw

    if ftype == "integer":
        if isinstance(raw, bool) or not isinstance(raw, int):
            # JSON numbers may arrive as int already; reject bool (subclass of int)
            if isinstance(raw, float) and raw == int(raw):
                raw = int(raw)
            elif isinstance(raw, str) and raw.lstrip("-").isdigit():
                raw = int(raw)
            else:
                raise ListingValidationError(
                    f"{label} must be an integer.", field=f"attributes.{key}"
                )
        if "min" in field and raw < int(field["min"]):
            raise ListingValidationError(
                f"{label} is below minimum.", field=f"attributes.{key}"
            )
        if "max" in field and raw > int(field["max"]):
            raise ListingValidationError(
                f"{label} is above maximum.", field=f"attributes.{key}"
            )
        return int(raw)

    if ftype == "decimal":
        try:
            val = Decimal(str(raw))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ListingValidationError(
                f"{label} must be a decimal number.", field=f"attributes.{key}"
            ) from exc
        if "min" in field and val < Decimal(str(field["min"])):
            raise ListingValidationError(
                f"{label} is below minimum.", field=f"attributes.{key}"
            )
        if "max" in field and val > Decimal(str(field["max"])):
            raise ListingValidationError(
                f"{label} is above maximum.", field=f"attributes.{key}"
            )
        return str(val)

    if ftype == "enum":
        options = field.get("options") or []
        if raw not in options:
            raise ListingValidationError(
                f"{label} must be one of the allowed options.",
                field=f"attributes.{key}",
            )
        return raw

    raise ListingValidationError(
        f"{label} has unsupported type.", field=f"attributes.{key}"
    )
