from datetime import timedelta

from django.contrib import messages
from core.permissions import block_managers, get_business_for_user, staff_member_required
from django.db import models
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from lavages.models import WashLine

from .forms import ServiceForm
from .models import Service, ServiceCategory


DATE_FILTERS = (
    ("", "Toutes les dates"),
    ("today", "Aujourd’hui"),
    ("yesterday", "Hier"),
    ("this_week", "Semaine entière (en cours)"),
    ("last_week", "Semaine passée"),
    ("last_month", "Mois passé"),
)


def _period_range(key, today):
    week_start = today - timedelta(days=today.weekday())
    ranges = {
        "today": (today, today + timedelta(days=1)),
        "yesterday": (today - timedelta(days=1), today),
        "this_week": (week_start, week_start + timedelta(days=7)),
        "last_week": (week_start - timedelta(days=7), week_start),
    }
    if key == "last_month":
        month_end = today.replace(day=1)
        previous_month_end = month_end - timedelta(days=1)
        ranges["last_month"] = (previous_month_end.replace(day=1), month_end)
    return ranges.get(key)


@staff_member_required
@block_managers
def service_list(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "")
    date_labels = dict(DATE_FILTERS)
    if date_filter not in date_labels:
        date_filter = ""

    services = Service.objects.filter(business=business).select_related("category").annotate(
        has_been_used=Exists(WashLine.objects.filter(service_id=OuterRef("pk")))
    )
    date_range = _period_range(date_filter, today)
    if date_range:
        start_date, end_date = date_range
        services = services.filter(created_at__date__gte=start_date, created_at__date__lt=end_date)
    if query:
        search_filter = Q(name__icontains=query) | Q(description__icontains=query) | Q(category__name__icontains=query)
        if query.isdigit():
            search_filter |= Q(pk=int(query))
        services = services.filter(search_filter)

    stats = Service.objects.filter(business=business).aggregate(
        total=models.Count("pk"),
        active=models.Count("pk", filter=Q(is_active=True)),
        inactive=models.Count("pk", filter=Q(is_active=False)),
    )
    establishment = business
    return render(
        request,
        "catalogue/service_list.html",
        {
            "services": services.order_by("name"),
            "query": query,
            "date_filter": date_filter,
            "date_filters": DATE_FILTERS,
            "date_filter_label": date_labels[date_filter],
            "service_count": stats["total"],
            "active_count": stats["active"],
            "inactive_count": stats["inactive"],
            "currency_code": establishment.currency_code if establishment else "",
        },
    )


@staff_member_required
@block_managers
def service_create(request):
    business = get_business_for_user(request.user)
    form = ServiceForm(request.POST if request.method == "POST" else None, business=business)
    if request.method == "POST" and form.is_valid():
        service = form.save(commit=False)
        service.business = business
        service.save()
        messages.success(request, f"Le service « {service.name} » a été enregistré.")
        return redirect("catalogue:index")
    return render(request, "catalogue/service_form.html", {"form": form, "page_title": "Ajouter un service"})


@staff_member_required
@block_managers
def service_update(request, pk):
    business = get_business_for_user(request.user)
    service = get_object_or_404(Service, pk=pk, business=business)
    form = ServiceForm(request.POST if request.method == "POST" else None, instance=service, business=business)
    if request.method == "POST" and form.is_valid():
        service = form.save()
        messages.success(request, f"Le service « {service.name} » a été modifié.")
        return redirect("catalogue:index")
    return render(
        request,
        "catalogue/service_form.html",
        {"form": form, "page_title": f"Modifier le service : {service.name}", "service": service},
    )


@staff_member_required
@block_managers
def service_detail(request, pk):
    business = get_business_for_user(request.user)
    service = get_object_or_404(
        Service.objects.filter(business=business).annotate(wash_line_count=models.Count("wash_lines")),
        pk=pk,
    )
    establishment = business
    return render(
        request,
        "catalogue/service_detail.html",
        {"service": service, "currency_code": establishment.currency_code if establishment else ""},
    )


@staff_member_required
@block_managers
def service_delete_or_deactivate(request, pk):
    business = get_business_for_user(request.user)
    service = get_object_or_404(Service, pk=pk, business=business)
    used = service.wash_lines.exists()
    if request.method == "POST":
        if used:
            if service.is_active:
                service.is_active = False
                service.save(update_fields=["is_active"])
                messages.success(request, f"Le service « {service.name} » a été désactivé. Son historique est conservé.")
            else:
                messages.info(request, f"Le service « {service.name} » est déjà inactif.")
        else:
            name = service.name
            service.delete()
            messages.success(request, f"Le service « {name} » a été supprimé.")
        return redirect("catalogue:index")
    return render(request, "catalogue/service_delete_confirm.html", {"service": service, "used": used})


@staff_member_required
@block_managers
@require_POST
def category_quick_create(request):
    business = get_business_for_user(request.user)
    name = request.POST.get("name", "").strip()
    if not name:
        return JsonResponse({"error": "Saisis le nom de la catégorie."}, status=400)
    if len(name) > 100:
        return JsonResponse({"error": "Le nom ne peut pas dépasser 100 caractères."}, status=400)

    existing = ServiceCategory.objects.filter(business=business, name__iexact=name).first()
    if existing:
        return JsonResponse({"id": existing.pk, "name": existing.name, "created": False})

    try:
        with transaction.atomic():
            category = ServiceCategory.objects.create(business=business, name=name)
    except IntegrityError:
        category = ServiceCategory.objects.get(business=business, name__iexact=name)
        return JsonResponse({"id": category.pk, "name": category.name, "created": False})

    return JsonResponse({"id": category.pk, "name": category.name, "created": True})
