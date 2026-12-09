from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib import messages
from core.models import AccountProfile
from core.permissions import block_managers, get_business_for_user, owner_only, staff_member_required
from django.db import models
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from caisse.models import CashMovement
from lavages.models import WashLine

from .forms import EmployeeForm
from .models import Employee


DATE_FILTERS = (
    ("", "Toutes les dates"),
    ("today", "Aujourd’hui"),
    ("yesterday", "Hier"),
    ("this_week", "Semaine entière (en cours)"),
    ("last_week", "Semaine passée"),
    ("last_month", "Mois passé"),
)


def _provision_manager_account(form, employee, business):
    email = form.cleaned_data["manager_email"]
    password = form.cleaned_data["temporary_password"]
    user = form.reusable_manager_user
    if user:
        user.username = email
        user.email = email
        user.first_name = employee.full_name
        user.is_staff = True
        user.is_active = employee.is_active
        user.set_password(password)
        user.save(update_fields=("username", "email", "first_name", "is_staff", "is_active", "password"))
    else:
        user = get_user_model().objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=employee.full_name,
            is_staff=True,
            is_active=employee.is_active,
        )
    AccountProfile.objects.update_or_create(
        user=user,
        defaults={
            "phone": employee.phone,
            "business": business,
            "password_change_required": True,
        },
    )
    group, _ = Group.objects.get_or_create(name="Gérant")
    user.groups.add(group)
    employee.user = user
    return {
        "name": employee.full_name,
        "email": user.email,
        "password": password,
    }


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
        ranges["last_month"] = ((month_end - timedelta(days=1)).replace(day=1), month_end)
    return ranges.get(key)


def _employee_has_history(employee):
    return employee.wash_lines.exists() or employee.commission_payments.exists()


@staff_member_required
@block_managers
def employee_list(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "")
    date_labels = dict(DATE_FILTERS)
    if date_filter not in date_labels:
        date_filter = ""

    employees = Employee.objects.filter(business=business).annotate(
        has_wash_history=Exists(WashLine.objects.filter(washer_id=OuterRef("pk"))),
        has_cash_history=Exists(CashMovement.objects.filter(employee_id=OuterRef("pk"))),
    )
    date_range = _period_range(date_filter, today)
    if date_range:
        start_date, end_date = date_range
        employees = employees.filter(created_at__date__gte=start_date, created_at__date__lt=end_date)
    if query:
        search = Q(full_name__icontains=query) | Q(phone__icontains=query) | Q(role__icontains=query)
        if query.isdigit():
            search |= Q(pk=int(query))
        employees = employees.filter(search)

    stats = Employee.objects.filter(business=business).aggregate(
        total=models.Count("pk"),
        active=models.Count("pk", filter=Q(is_active=True)),
        inactive=models.Count("pk", filter=Q(is_active=False)),
    )
    return render(
        request,
        "personnel/employee_list.html",
        {
            "employees": employees.order_by("full_name"),
            "query": query,
            "date_filter": date_filter,
            "date_filters": DATE_FILTERS,
            "date_filter_label": date_labels[date_filter],
            "employee_count": stats["total"],
            "active_count": stats["active"],
            "inactive_count": stats["inactive"],
        },
    )


@staff_member_required
@owner_only
@block_managers
def employee_create(request):
    business = get_business_for_user(request.user)
    initial = {"role": Employee.Role.MANAGER} if request.GET.get("role") == Employee.Role.MANAGER else None
    form = EmployeeForm(request.POST if request.method == "POST" else None, business=business, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            employee = form.save(commit=False)
            employee.business = business
            manager_credentials = None
            if employee.role == Employee.Role.MANAGER:
                manager_credentials = _provision_manager_account(form, employee, business)
            employee.save()
        if manager_credentials:
            request.session["manager_credentials"] = manager_credentials
            return redirect("personnel:manager_credentials")
        messages.success(request, f"La fiche de {employee.full_name} a été créée.")
        return redirect("personnel:index")
    return render(request, "personnel/employee_form.html", {"form": form, "page_title": "Ajouter un employé", "has_manager_account": False})


@staff_member_required
@owner_only
def manager_credentials(request):
    credentials = request.session.pop("manager_credentials", None)
    if not credentials:
        return redirect("personnel:index")
    return render(request, "personnel/manager_credentials.html", {"credentials": credentials})


@staff_member_required
@owner_only
@block_managers
def employee_update(request, pk):
    business = get_business_for_user(request.user)
    employee = get_object_or_404(Employee, pk=pk, business=business)
    form = EmployeeForm(request.POST if request.method == "POST" else None, instance=employee, business=business)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            employee = form.save(commit=False)
            manager_credentials = None
            if employee.role == Employee.Role.MANAGER and employee.user_id is None:
                manager_credentials = _provision_manager_account(form, employee, business)
            elif employee.user_id:
                employee.user.email = form.cleaned_data["manager_email"]
                employee.user.username = form.cleaned_data["manager_email"]
                employee.user.is_active = employee.is_active
                employee.user.save(update_fields=["email", "username", "is_active"])
                AccountProfile.objects.update_or_create(
                    user=employee.user,
                    defaults={"phone": employee.phone, "business": business},
                )
            employee.save()
        if manager_credentials:
            request.session["manager_credentials"] = manager_credentials
            return redirect("personnel:manager_credentials")
        messages.success(request, f"La fiche de {employee.full_name} a été modifiée.")
        return redirect("personnel:index")
    return render(
        request,
        "personnel/employee_form.html",
        {"form": form, "page_title": f"Modifier : {employee.full_name}", "employee": employee, "has_manager_account": bool(employee.user_id)},
    )


@staff_member_required
@block_managers
def employee_detail(request, pk):
    business = get_business_for_user(request.user)
    employee = get_object_or_404(
        Employee.objects.select_related("user").annotate(
            wash_line_count=models.Count("wash_lines", distinct=True),
            cash_movement_count=models.Count("commission_payments", distinct=True),
        ),
        pk=pk,
        business=business,
    )
    return render(
        request,
        "personnel/employee_detail.html",
        {
            "employee": employee,
            "has_history": _employee_has_history(employee),
            "manager_login_email": employee.user.email if employee.role == Employee.Role.MANAGER and employee.user_id else "",
        },
    )


@staff_member_required
@block_managers
def employee_delete_or_deactivate(request, pk):
    business = get_business_for_user(request.user)
    employee = get_object_or_404(Employee, pk=pk, business=business)
    used = _employee_has_history(employee)
    if request.method == "POST":
        if employee.user_id:
            employee.user.is_active = False
            employee.user.save(update_fields=["is_active"])
        if used:
            if employee.is_active:
                employee.is_active = False
                employee.save(update_fields=["is_active"])
                messages.success(request, f"{employee.full_name} a été désactivé. Son historique est conservé.")
            else:
                messages.info(request, f"{employee.full_name} est déjà inactif.")
        else:
            name = employee.full_name
            employee.delete()
            messages.success(request, f"La fiche de {name} a été supprimée.")
        return redirect("personnel:index")
    return render(request, "personnel/employee_delete_confirm.html", {"employee": employee, "used": used})
