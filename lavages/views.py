import uuid
from datetime import timedelta

from core.permissions import get_business_for_user, scope_to_manager, staff_member_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from core.money import format_money

from .forms import WashCancellationForm, WashPaymentForm, WashRegistrationForm
from .models import Wash
from .qr_codes import qr_svg_data_uri
from caisse.models import CashMovement


@staff_member_required
def wash_list(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    today_washes = scope_to_manager(Wash.objects.filter(business=business, created_at__date=today), request.user, "created_by").exclude(status=Wash.Status.CANCELLED)
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "")
    date_filters = (
        ("", "Toutes les dates"),
        ("today", "Aujourd’hui"),
        ("yesterday", "Hier"),
        ("this_week", "Semaine entière (en cours)"),
        ("last_week", "Semaine passée"),
        ("last_month", "Mois passé"),
    )
    date_filter_labels = dict(date_filters)

    washes = (
        scope_to_manager(Wash.objects.filter(business=business), request.user, "created_by").select_related("customer", "vehicle", "created_by")
        .prefetch_related("lines")
        .order_by("-created_at")
    )
    week_start = today - timedelta(days=today.weekday())
    date_ranges = {
        "today": (today, today + timedelta(days=1)),
        "yesterday": (today - timedelta(days=1), today),
        "this_week": (week_start, week_start + timedelta(days=7)),
        "last_week": (week_start - timedelta(days=7), week_start),
    }
    if date_filter == "last_month":
        month_end = today.replace(day=1)
        previous_month_end = month_end - timedelta(days=1)
        date_ranges["last_month"] = (previous_month_end.replace(day=1), month_end)
    if date_filter not in date_filter_labels:
        date_filter = ""
    if date_filter in date_ranges:
        range_start, range_end = date_ranges[date_filter]
        washes = washes.filter(created_at__date__gte=range_start, created_at__date__lt=range_end)
    if query:
        search_filter = Q(customer__full_name__icontains=query) | Q(vehicle__registration__icontains=query)
        if query.isdigit():
            search_filter |= Q(pk=int(query))
        try:
            reference = uuid.UUID(query)
        except ValueError:
            pass
        else:
            search_filter |= Q(reference=reference)
        washes = washes.filter(search_filter)

    context = {
        "query": query,
        "date_filter": date_filter,
        "date_filters": date_filters,
        "date_filter_label": date_filter_labels[date_filter],
        "washes": washes,
        "today": today,
        "wash_count": today_washes.count(),
        "in_progress_count": today_washes.filter(status=Wash.Status.IN_PROGRESS).count(),
        "completed_count": today_washes.filter(status=Wash.Status.COMPLETED).count(),
        "waiting_count": today_washes.filter(status=Wash.Status.WAITING).count(),
    }
    return render(request, "lavages/wash_list.html", context)


@staff_member_required
def create_wash(request):
    business = get_business_for_user(request.user)
    form = WashRegistrationForm(request.POST if request.method == "POST" else None, business=business)
    service_prices = {
        str(service.pk): str(service.price)
        for service in form.fields["service"].queryset
    }
    if request.method == "POST" and form.is_valid():
        wash = form.save(user=request.user)
        messages.success(
            request,
            f"Lavage #{wash.pk} enregistré. Référence reçu / lavage : {wash.reference}.",
        )
        return redirect("lavages:index")
    return render(
        request,
        "lavages/wash_form.html",
        {"form": form, "service_prices": service_prices},
    )


@staff_member_required
def wash_detail(request, pk):
    business = get_business_for_user(request.user)
    wash = get_object_or_404(
        scope_to_manager(Wash.objects.filter(business=business), request.user, "created_by").select_related("customer", "vehicle", "created_by").prefetch_related("lines__washer", "lines__service"),
        pk=pk,
    )
    payment_history = wash.cash_movements.filter(movement_type=CashMovement.Type.WASH_PAYMENT).order_by("-occurred_at")
    payment = payment_history.filter(is_voided=False).first()
    refunds = wash.cash_movements.filter(expense_category="Remboursement de lavage")
    establishment = business
    tracking_url = request.build_absolute_uri(reverse("lavages:public_tracking", kwargs={"tracking_token": wash.tracking_token}))
    return render(
        request,
        "lavages/wash_detail.html",
        {
            "wash": wash,
            "wash_payment": payment,
            "wash_payment_history": payment_history,
            "wash_refunds": refunds,
            "tracking_url": tracking_url,
            "tracking_qr": qr_svg_data_uri(tracking_url),
            "currency_code": establishment.currency_code if establishment else "",
        },
    )


@staff_member_required
def record_wash_payment(request, pk):
    business = get_business_for_user(request.user)
    wash = get_object_or_404(scope_to_manager(Wash.objects.filter(business=business), request.user, "created_by").select_related("customer", "vehicle"), pk=pk)
    existing_payment = wash.cash_movements.filter(
        movement_type=CashMovement.Type.WASH_PAYMENT,
        is_voided=False,
    ).first()
    if wash.status == Wash.Status.CANCELLED:
        messages.error(request, "Un lavage annulé ne peut pas être encaissé.")
        return redirect("lavages:detail", pk=wash.pk)
    if existing_payment:
        messages.info(request, "Le paiement total de ce lavage est déjà enregistré.")
        return redirect("lavages:detail", pk=wash.pk)
    if wash.service_total <= 0:
        messages.error(request, "Le montant total du lavage doit être supérieur à zéro pour enregistrer un paiement.")
        return redirect("lavages:detail", pk=wash.pk)

    form = WashPaymentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            locked_wash = scope_to_manager(Wash.objects.select_for_update().filter(business=business), request.user, "created_by").get(pk=pk)
            existing_payment = CashMovement.objects.filter(
                wash=locked_wash,
                movement_type=CashMovement.Type.WASH_PAYMENT,
                is_voided=False,
            ).exists()
            if locked_wash.status == Wash.Status.CANCELLED:
                messages.error(request, "Un lavage annulé ne peut pas être encaissé.")
            elif existing_payment:
                messages.info(request, "Le paiement total de ce lavage est déjà enregistré.")
            else:
                CashMovement.objects.create(
                    business=business,
                    movement_type=CashMovement.Type.WASH_PAYMENT,
                    amount=locked_wash.service_total,
                    payment_method=form.cleaned_data["payment_method"],
                    description=f"Paiement total du lavage #{locked_wash.pk}",
                    wash=locked_wash,
                    recorded_by=request.user,
                )
                messages.success(request, f"Paiement total de {format_money(locked_wash.service_total)} enregistré en caisse.")
            return redirect("lavages:detail", pk=locked_wash.pk)

    establishment = business
    return render(
        request,
        "lavages/wash_payment_form.html",
        {
            "wash": wash,
            "form": form,
            "total": wash.service_total,
            "currency_code": establishment.currency_code if establishment else "",
        },
    )


@staff_member_required
def wash_receipt(request, pk):
    business = get_business_for_user(request.user)
    wash = get_object_or_404(
        scope_to_manager(Wash.objects.filter(business=business), request.user, "created_by").select_related("customer", "vehicle", "created_by").prefetch_related("lines__washer", "lines__service"),
        pk=pk,
    )
    establishment = business
    payment_history = wash.cash_movements.filter(movement_type=CashMovement.Type.WASH_PAYMENT).order_by("-occurred_at")
    wash_payment = payment_history.filter(is_voided=False).first()
    wash_refunds = wash.cash_movements.filter(expense_category="Remboursement de lavage")
    tracking_url = request.build_absolute_uri(reverse("lavages:public_tracking", kwargs={"tracking_token": wash.tracking_token}))
    return render(
        request,
        "lavages/wash_receipt.html",
        {
            "wash": wash,
            "establishment": establishment,
            "wash_payment": wash_payment,
            "wash_payment_history": payment_history,
            "wash_refunds": wash_refunds,
            "tracking_url": tracking_url,
            "tracking_qr": qr_svg_data_uri(tracking_url),
            "currency_code": establishment.currency_code if establishment else "",
        },
    )


@never_cache
@require_GET
def public_wash_tracking(request, tracking_token):
    wash = get_object_or_404(
        Wash.objects.prefetch_related("lines"),
        tracking_token=tracking_token,
    )
    return render(request, "lavages/wash_tracking.html", {"wash": wash})


@staff_member_required
@require_POST
def advance_wash_status(request, pk):
    wash = get_object_or_404(scope_to_manager(Wash.objects.filter(business=get_business_for_user(request.user)), request.user, "created_by"), pk=pk)
    next_status = {
        Wash.Status.WAITING: Wash.Status.IN_PROGRESS,
        Wash.Status.IN_PROGRESS: Wash.Status.COMPLETED,
    }.get(wash.status)

    if next_status:
        wash.status = next_status
        wash.save(update_fields=["status"])
        messages.success(request, f"Lavage #{wash.pk} : {wash.get_status_display()}.")

    next_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("lavages:index")


@staff_member_required
def delete_or_cancel_wash(request, pk):
    business = get_business_for_user(request.user)
    wash = get_object_or_404(scope_to_manager(Wash.objects.filter(business=business), request.user, "created_by"), pk=pk)
    has_cash_movements = wash.cash_movements.exists()

    if wash.status == Wash.Status.CANCELLED:
        messages.info(request, f"Le lavage #{wash.pk} est déjà annulé.")
        return redirect("lavages:detail", pk=wash.pk)

    if request.method == "POST":
        if has_cash_movements:
            form = WashCancellationForm(request.POST)
            if form.is_valid():
                reason = form.cleaned_data["reason"].strip()
                with transaction.atomic():
                    wash.status = Wash.Status.CANCELLED
                    wash.cancellation_reason = reason
                    wash.cancelled_at = timezone.now()
                    wash.cancelled_by = request.user
                    wash.save(update_fields=["status", "cancellation_reason", "cancelled_at", "cancelled_by"])

                    payments = wash.cash_movements.filter(
                        movement_type=CashMovement.Type.WASH_PAYMENT,
                        is_voided=False,
                    )
                    for payment in payments:
                        CashMovement.objects.create(
                            business=business,
                            movement_type=CashMovement.Type.OTHER_EXPENSE,
                            amount=payment.amount,
                            payment_method=payment.payment_method,
                            description=f"Remboursement — lavage #{wash.pk} — {reason}",
                            expense_category="Remboursement de lavage",
                            wash=wash,
                            recorded_by=request.user,
                        )
                messages.success(request, f"Lavage #{wash.pk} annulé. L’historique et le remboursement sont enregistrés.")
                return redirect("lavages:index")
        else:
            with transaction.atomic():
                wash_number = wash.pk
                wash.delete()
            messages.success(request, f"Lavage #{wash_number} supprimé.")
            return redirect("lavages:index")
    else:
        form = WashCancellationForm()

    return render(
        request,
        "lavages/wash_delete_confirm.html",
        {"wash": wash, "has_cash_movements": has_cash_movements, "form": form if has_cash_movements else None},
    )
