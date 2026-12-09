from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.db import OperationalError
from django.shortcuts import redirect
from django.urls import reverse

from .models import AccountProfile


class RequirePasswordChangeMiddleware:
    """Keep a manager with a temporary password on the password-change screen."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.allowed_paths = {
            reverse("core:password_change"),
            reverse("core:logout"),
        }
        self.static_prefixes = tuple(
            f"/{url.lstrip('/')}" for url in (settings.STATIC_URL, settings.MEDIA_URL) if url
        )

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated:
            path = request.path_info
            if path not in self.allowed_paths and not path.startswith(self.static_prefixes):
                must_change = AccountProfile.objects.filter(
                    user_id=user.pk,
                    password_change_required=True,
                ).exists()
                if must_change:
                    return redirect("core:password_change")
        return self.get_response(request)


class SubscriptionAccessMiddleware:
    """Keep expired establishments read-only while leaving billing reachable."""

    billing_path = "/abonnement/"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and user.is_superuser:
            operator_prefix = reverse("core:operator_dashboard")
            admin_prefix = "/j_@!me_m@m@n/"
            allowed_paths = {reverse("core:logout"), reverse("core:password_change")}
            if (
                not request.path_info.startswith(operator_prefix)
                and not request.path_info.startswith(admin_prefix)
                and request.path_info not in allowed_paths
                and not request.path_info.startswith((settings.STATIC_URL, settings.MEDIA_URL))
            ):
                return redirect("core:operator_dashboard")
        elif user and user.is_authenticated:
            from .models import BusinessProfile, BusinessSubscription

            business = BusinessProfile.objects.filter(owner=user).first()
            if business is None:
                profile = AccountProfile.objects.select_related("business").filter(user=user).first()
                business = profile.business if profile else None
            if business and not business.is_legacy:
                subscription = BusinessSubscription.objects.filter(business=business).first()
                if subscription:
                    request.business_subscription = subscription
                    request.subscription_status = subscription.status
                    request.subscription_grace_ends_at = subscription.access_ends_at + timedelta(days=3)
                    if subscription.is_read_only and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                        allowed_write_prefixes = (
                            self.billing_path,
                            reverse("core:logout"),
                            reverse("core:password_change"),
                            reverse("core:support_center"),
                        )
                        if not any(request.path_info.startswith(path) for path in allowed_write_prefixes):
                            messages.warning(request, "L’abonnement a expiré. Consulte l’abonnement pour rétablir l’accès complet.")
                            return redirect("core:subscription")
        return self.get_response(request)


class AuditTrailMiddleware:
    """Record successful authenticated write requests without storing form data."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and user and user.is_authenticated and response.status_code < 400:
            from .models import AccountProfile, AuditEvent, BusinessProfile

            business = BusinessProfile.objects.filter(owner=user).first()
            if business is None:
                profile = AccountProfile.objects.select_related("business").filter(user=user).first()
                business = profile.business if profile else None
            try:
                AuditEvent.objects.create(
                    actor=user,
                    business=business,
                    method=request.method,
                    path=request.path_info[:255],
                    response_status=response.status_code,
                )
            except OperationalError:
                pass  # The audit table is created by the pending core migration.
        return response
