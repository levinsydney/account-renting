"""Project-wide model convention checks.

These run on every ``manage.py check`` and are CI-gateable. Each enforces a
naming or structural convention documented in CONTEXT.md so drift is caught
before merge, not during code review.
"""

from django.apps import apps
from django.core.checks import Error, Tags, register

# Field names that look like a lifecycle column but should be 'status'.
_LIFECYCLE_SYNONYMS = frozenset({"state", "phase", "stage"})


def _project_models():
    """Yield models that belong to our project (skip Django built-ins)."""
    for model in apps.get_models():
        module = model.__module__ or ""
        if module.startswith("apps.") or module.startswith("common."):
            yield model


@register(Tags.models)
def check_lifecycle_field_naming(app_configs, **kwargs):
    """A model's lifecycle CharField(choices=...) must be named 'status'.

    Catches drift like 'state' or 'phase' that should be 'status' to match
    the convention used by Listing, Order, and Payment.
    """
    errors = []
    for model in _project_models():
        for field in model._meta.fields:
            if field.choices and field.name in _LIFECYCLE_SYNONYMS:
                errors.append(
                    Error(
                        f"{model.__name__}.{field.name}: lifecycle field must be "
                        f"named 'status' (found '{field.name}').",
                        obj=model,
                        id="common.E001",
                    )
                )
    return errors


@register(Tags.models)
def check_fk_related_names(app_configs, **kwargs):
    """Every ForeignKey and OneToOneField must have an explicit related_name.

    Prevents Django's default '_set' reverse manager from silently drifting
    from the project convention (plural for 1:N, singular for 1:1).
    """
    errors = []
    for model in _project_models():
        for field in model._meta.fields:
            if field.is_relation and (field.many_to_one or field.one_to_one):
                if not field.remote_field.related_name:
                    errors.append(
                        Error(
                            f"{model.__name__}.{field.name}: missing related_name "
                            f"(use explicit related_name, not the default '_set').",
                            obj=model,
                            id="common.E010",
                        )
                    )
    return errors


_FORBIDDEN_DOMAIN_ALIASES = frozenset({"customer", "ad", "booking", "trade"})


@register(Tags.models)
def check_ubiquitous_language_naming(app_configs, **kwargs):
    """Ensure models and fields do not use forbidden non-domain term aliases.

    Enforces DDD Ubiquitous Language terms defined in GLOSSARY.md and CONTEXT.md.
    """
    errors = []
    for model in _project_models():
        for field in model._meta.fields:
            if field.name.lower() in _FORBIDDEN_DOMAIN_ALIASES:
                errors.append(
                    Error(
                        f"{model.__name__}.{field.name}: field uses forbidden non-domain alias "
                        f"'{field.name}' (see GLOSSARY.md / CONTEXT.md).",
                        obj=model,
                        id="common.E011",
                    )
                )
    return errors

