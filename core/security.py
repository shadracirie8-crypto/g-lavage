import hashlib
import hmac

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType


ADMINISTRATOR_MODELS = (
    ("core", "businessprofile"),
    ("personnel", "employee"),
    ("catalogue", "servicecategory"),
    ("catalogue", "service"),
    ("clients", "customer"),
    ("clients", "vehicle"),
    ("lavages", "wash"),
    ("lavages", "washline"),
    ("caisse", "cashmovement"),
    ("caisse", "cashclosing"),
)


def assign_establishment_administrator(user):
    """Give an establishment owner Django Admin access to scoped app models."""
    group, _ = Group.objects.get_or_create(name="Administrateur")
    content_types = ContentType.objects.filter(
        app_label__in={app_label for app_label, _ in ADMINISTRATOR_MODELS},
        model__in={model for _, model in ADMINISTRATOR_MODELS},
    )
    permissions = Permission.objects.filter(
        content_type__in=content_types,
        codename__regex=r"^(add|change|delete|view)_",
    )
    group.permissions.add(*permissions)
    user.groups.add(group)


def registration_address_digest(remote_address):
    """Return a non-reversible, app-specific identifier for a client address."""
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        (remote_address or "unknown").encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def private_identifier_digest(value):
    """Hash a login identifier without retaining the submitted address/name."""
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        (value or "unknown").strip().casefold().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
