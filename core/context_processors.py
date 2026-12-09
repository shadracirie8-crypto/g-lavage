from .permissions import has_manager_role
from .models import BusinessProfile


def account_roles(request):
    user = request.user
    return {
        "is_manager": has_manager_role(user),
        "is_business_owner": user.is_authenticated and BusinessProfile.objects.filter(owner=user).exists(),
    }
