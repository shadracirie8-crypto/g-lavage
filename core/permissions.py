from functools import wraps

from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import PermissionDenied


def has_administrator_role(user):
    """Return True for superusers or users in the Django Administrateur group."""
    if not user.is_authenticated:
        return False
    return user.is_superuser or user.groups.filter(name="Administrateur").exists()


def has_manager_role(user):
    return user.is_authenticated and user.groups.filter(name="Gérant").exists()


def scope_to_manager(queryset, user, actor_field):
    """Limit manager queries to rows created by that manager; admins stay global."""
    if has_manager_role(user) and not has_administrator_role(user):
        return queryset.filter(**{actor_field: user})
    return queryset


def get_business_for_user(user):
    if not user.is_authenticated:
        raise PermissionDenied
    from core.models import AccountProfile, BusinessProfile

    business = BusinessProfile.objects.filter(owner=user).first()
    if business:
        return business
    account = AccountProfile.objects.select_related("business").filter(user=user).first()
    if account and account.business_id:
        return account.business
    raise PermissionDenied("Aucun établissement n’est associé à ce compte.")


staff_member_required = user_passes_test(
    lambda user: user.is_active and user.is_staff,
    login_url="core:login",
)


def owner_only(view_func):
    @wraps(view_func)
    @user_passes_test(lambda user: user.is_authenticated, login_url="core:login")
    def wrapped(request, *args, **kwargs):
        from core.models import BusinessProfile

        if not BusinessProfile.objects.filter(owner=request.user).exists():
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped


def block_managers(view_func):
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if has_manager_role(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped
