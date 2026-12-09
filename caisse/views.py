from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib import messages
from core.permissions import get_business_for_user, scope_to_manager, staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from core.money import format_money
from core.permissions import has_administrator_role
from lavages.models import Wash, WashLine
from personnel.models import Employee

from .forms import CashClosingForm, CancellationReasonForm, CommissionPaymentForm, ExpenseForm
from .models import CashClosing, CashMovement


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


def _employee_totals(queryset, employee_field, amount_field):
    rows = queryset.values(employee_field).annotate(total=Sum(amount_field)).values_list(employee_field, "total")
    return {employee_id: amount or Decimal("0.00") for employee_id, amount in rows}


def _paragraph(value, style):
    plain_text = str(value or "-").replace("—", "-").replace("–", "-").replace("‑", "-")
    text = escape(plain_text).replace("\n", "<br/>")
    from reportlab.platypus import Paragraph

    return Paragraph(text, style)


def _cash_register_pdf(movements, *, date_label, movement_label, query, currency_code):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="Journal de caisse AutoLav",
    )
    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    meta_style = ParagraphStyle("CashMeta", parent=styles["Normal"], fontSize=8, leading=11, textColor=colors.HexColor("#52616b"))
    cell_style = ParagraphStyle("CashCell", parent=styles["Normal"], fontName="Helvetica", fontSize=7.2, leading=8.6, alignment=TA_LEFT)
    header_style = ParagraphStyle("CashHeader", parent=cell_style, fontName="Helvetica-Bold", textColor=colors.white)

    story = [Paragraph("Journal de caisse - AutoLav", title_style)]
    filter_text = f"Période : {escape(date_label)} · Type : {escape(movement_label)}"
    if query:
        filter_text += f" · Recherche : {escape(query)}"
    story.extend([Paragraph(filter_text, meta_style), Spacer(1, 5 * mm)])

    headers = ("Date", "Type", "Motif / référence", "Moyen", "Entrée", "Sortie", "Enregistré par", "État")
    rows = [[_paragraph(label, header_style) for label in headers]]
    incoming_types = (CashMovement.Type.WASH_PAYMENT, CashMovement.Type.OTHER_INCOME)
    for movement in movements:
        description = movement.description or movement.expense_category or "—"
        if movement.wash:
            description += f"\nLavage {movement.wash.reference}"
        if movement.employee:
            description += f"\n{movement.employee.full_name}"
        if movement.reversal_of:
            description += f"\nContrepassation du mouvement #{movement.reversal_of_id}"
        if movement.is_voided and movement.void_reason:
            description += f"\nMotif d’annulation : {movement.void_reason}"
        status = "Annulé" if movement.is_voided else "Contrepassation" if movement.reversal_of_id else "Enregistré"
        amount = format_money(movement.amount, currency_code)
        incoming = amount if movement.movement_type in incoming_types else "—"
        outgoing = amount if movement.movement_type not in incoming_types else "—"
        values = (
            movement.occurred_at.strftime("%d/%m/%Y %H:%M"),
            movement.get_movement_type_display(),
            description,
            movement.get_payment_method_display(),
            incoming,
            outgoing,
            movement.recorded_by.username if movement.recorded_by else "—",
            status,
        )
        rows.append([_paragraph(value, cell_style) for value in values])
    has_no_movements = len(rows) == 1
    if has_no_movements:
        rows.append([_paragraph("Aucun mouvement pour ces filtres.", cell_style)] + [""] * 7)

    table = Table(rows, colWidths=[72, 94, 210, 92, 72, 72, 80, 75], repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18364a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d5dde3")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7f9")]),
            ]
        )
    )
    if has_no_movements:
        table.setStyle(TableStyle([("SPAN", (0, 1), (-1, 1))]))
    story.append(table)

    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#52616b"))
        canvas.drawString(12 * mm, 8 * mm, f"Généré le {timezone.localtime().strftime('%d/%m/%Y %H:%M')}")
        canvas.drawRightString(landscape(A4)[0] - 12 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="journal-caisse-{timezone.localdate().isoformat()}.pdf"'
    return response


@staff_member_required
def cash_register(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "")
    movement_filter = request.GET.get("type", "")
    date_labels = dict(DATE_FILTERS)
    movement_labels = dict(CashMovement.Type.choices)
    if date_filter not in date_labels:
        date_filter = ""
    if movement_filter not in movement_labels:
        movement_filter = ""

    incoming_types = (CashMovement.Type.WASH_PAYMENT, CashMovement.Type.OTHER_INCOME)
    cancellable_movement_types = (
        CashMovement.Type.WASH_PAYMENT,
        CashMovement.Type.COMMISSION_PAYMENT,
        CashMovement.Type.EXPENSE,
        CashMovement.Type.OTHER_EXPENSE,
    )
    outgoing_types = (
        CashMovement.Type.EXPENSE,
        CashMovement.Type.COMMISSION_PAYMENT,
        CashMovement.Type.OTHER_EXPENSE,
    )
    ledger_movements = scope_to_manager(CashMovement.objects.filter(business=business), request.user, "recorded_by")
    totals = ledger_movements.aggregate(
        incoming=Sum("amount", filter=Q(movement_type__in=incoming_types)),
        outgoing=Sum("amount", filter=Q(movement_type__in=outgoing_types)),
    )
    today_totals = ledger_movements.filter(occurred_at__date=today).aggregate(
        incoming=Sum("amount", filter=Q(movement_type__in=incoming_types)),
        outgoing=Sum("amount", filter=Q(movement_type__in=outgoing_types)),
    )
    incoming = totals["incoming"] or Decimal("0.00")
    outgoing = totals["outgoing"] or Decimal("0.00")
    today_incoming = today_totals["incoming"] or Decimal("0.00")
    today_outgoing = today_totals["outgoing"] or Decimal("0.00")

    movements = scope_to_manager(CashMovement.objects.filter(business=business), request.user, "recorded_by").select_related(
        "wash__customer", "wash__vehicle", "employee", "recorded_by", "reversal_of"
    ).annotate(has_reversal=Exists(CashMovement.objects.filter(business=business, reversal_of_id=OuterRef("pk"))))
    date_range = _period_range(date_filter, today)
    if date_range:
        start_date, end_date = date_range
        movements = movements.filter(occurred_at__date__gte=start_date, occurred_at__date__lt=end_date)
    if movement_filter:
        movements = movements.filter(movement_type=movement_filter)
    if query:
        search = (
            Q(description__icontains=query)
            | Q(expense_category__icontains=query)
            | Q(wash__reference__icontains=query)
            | Q(wash__customer__full_name__icontains=query)
            | Q(wash__vehicle__registration__icontains=query)
            | Q(employee__full_name__icontains=query)
            | Q(recorded_by__username__icontains=query)
        )
        if query.isdigit():
            search |= Q(pk=int(query))
        movements = movements.filter(search)

    establishment = business
    export = request.GET.get("export", "")
    if export == "pdf":
        return _cash_register_pdf(
            movements,
            date_label=date_labels[date_filter],
            movement_label=movement_labels.get(movement_filter, "Tous les types"),
            query=query,
            currency_code=establishment.currency_code if establishment else "",
        )

    return render(
        request,
        "caisse/cash_register.html",
        {
            "movements": movements,
            "query": query,
            "date_filter": date_filter,
            "date_filters": DATE_FILTERS,
            "date_filter_label": date_labels[date_filter],
            "movement_filter": movement_filter,
            "movement_types": CashMovement.Type.choices,
            "movement_filter_label": movement_labels.get(movement_filter, "Tous les types"),
            "current_balance": incoming - outgoing,
            "today_incoming": today_incoming,
            "today_outgoing": today_outgoing,
            "currency_code": establishment.currency_code if establishment else "",
            "incoming_types": incoming_types,
            "cancellable_movement_types": cancellable_movement_types,
            "can_manage_cash": has_administrator_role(request.user),
            "auto_print": export == "print",
        },
    )


@login_required
def cancel_cash_movement(request, movement_id):
    business = get_business_for_user(request.user)
    if not has_administrator_role(request.user):
        raise PermissionDenied
    movement = get_object_or_404(CashMovement, pk=movement_id, business=business)
    if movement.movement_type not in {
        CashMovement.Type.WASH_PAYMENT,
        CashMovement.Type.COMMISSION_PAYMENT,
        CashMovement.Type.EXPENSE,
        CashMovement.Type.OTHER_EXPENSE,
    }:
        raise PermissionDenied
    next_url = request.POST.get("next") or request.GET.get("next", "")
    if movement.is_voided or movement.reversal_of_id or CashMovement.objects.filter(business=business, reversal_of=movement).exists():
        messages.info(request, "Ce mouvement est déjà annulé ou contrepassé.")
        if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("caisse:index")

    form = CancellationReasonForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        reason = form.cleaned_data["reason"].strip()
        with transaction.atomic():
            movement = CashMovement.objects.select_for_update().get(pk=movement_id, business=business)
            if movement.is_voided or movement.reversal_of_id or CashMovement.objects.filter(business=business, reversal_of=movement).exists():
                messages.info(request, "Ce mouvement a déjà été annulé ou contrepassé.")
            else:
                movement.is_voided = True
                movement.void_reason = reason
                movement.voided_at = timezone.now()
                movement.voided_by = request.user
                movement.save(update_fields=["is_voided", "void_reason", "voided_at", "voided_by"])
                inverse_type = (
                    CashMovement.Type.OTHER_EXPENSE
                    if movement.movement_type in {CashMovement.Type.WASH_PAYMENT, CashMovement.Type.OTHER_INCOME}
                    else CashMovement.Type.OTHER_INCOME
                )
                CashMovement.objects.create(
                    business=business,
                    movement_type=inverse_type,
                    amount=movement.amount,
                    payment_method=movement.payment_method,
                    description=f"Contrepassation du mouvement #{movement.pk} — {reason}",
                    expense_category="Annulation de mouvement de caisse",
                    wash=movement.wash,
                    employee=movement.employee,
                    recorded_by=request.user,
                    reversal_of=movement,
                )
                messages.success(request, f"Le mouvement #{movement.pk} a été annulé. L’historique est conservé.")
        if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("caisse:index")

    establishment = business
    return render(
        request,
        "caisse/cash_movement_cancel_confirm.html",
        {
            "form": form,
            "movement": movement,
            "next_url": next_url,
            "currency_code": establishment.currency_code if establishment else "",
        },
    )


def _next_month_start(month_start):
    return date(month_start.year + (month_start.month == 12), 1 if month_start.month == 12 else month_start.month + 1, 1)


def _cash_closing_totals(month_start, month_end, business):
    incoming_types = (CashMovement.Type.WASH_PAYMENT, CashMovement.Type.OTHER_INCOME)
    outgoing_types = (
        CashMovement.Type.EXPENSE,
        CashMovement.Type.COMMISSION_PAYMENT,
        CashMovement.Type.OTHER_EXPENSE,
    )
    prior = CashMovement.objects.filter(business=business, occurred_at__date__lt=month_start).aggregate(
        incoming=Sum("amount", filter=Q(movement_type__in=incoming_types)),
        outgoing=Sum("amount", filter=Q(movement_type__in=outgoing_types)),
    )
    period = CashMovement.objects.filter(business=business, occurred_at__date__gte=month_start, occurred_at__date__lt=month_end)
    current = period.aggregate(
        incoming=Sum("amount", filter=Q(movement_type__in=incoming_types)),
        outgoing=Sum("amount", filter=Q(movement_type__in=outgoing_types)),
    )
    opening = (prior["incoming"] or Decimal("0.00")) - (prior["outgoing"] or Decimal("0.00"))
    incoming = current["incoming"] or Decimal("0.00")
    outgoing = current["outgoing"] or Decimal("0.00")
    return {
        "opening_balance": opening,
        "total_incoming": incoming,
        "total_outgoing": outgoing,
        "closing_balance": opening + incoming - outgoing,
    }


@login_required
def cash_closing(request):
    business = get_business_for_user(request.user)
    if not has_administrator_role(request.user):
        raise PermissionDenied

    today = timezone.localdate()
    previous_month_end = today.replace(day=1) - timedelta(days=1)
    default_month = previous_month_end.replace(day=1).strftime("%Y-%m")
    form = CashClosingForm(request.POST if request.method == "POST" else request.GET or None, initial={"month": default_month})
    preview = None
    existing_closing = None
    closing_month = None

    if form.is_valid():
        closing_month = form.cleaned_data["month"]
        month_end = _next_month_start(closing_month)
        existing_closing = CashClosing.objects.filter(business=business, period_start=closing_month).first()
        if month_end - timedelta(days=1) > today:
            form.add_error("month", "Tu peux clôturer ce mois à partir de son dernier jour.")
        elif CashClosing.objects.filter(business=business, period_start__gt=closing_month).exists():
            form.add_error("month", "Clôture les mois dans l’ordre chronologique ; un mois ultérieur est déjà clôturé.")
        elif not existing_closing:
            preview = _cash_closing_totals(closing_month, month_end, business)

        if request.method == "POST" and not existing_closing and preview:
            try:
                with transaction.atomic():
                    existing_closing = CashClosing.objects.create(
                        business=business,
                        period_start=closing_month,
                        period_end=month_end,
                        closed_by=request.user,
                        **preview,
                    )
            except IntegrityError:
                form.add_error("month", "Ce mois vient d’être clôturé par un autre administrateur.")
            else:
                messages.success(request, f"Le mois de {closing_month:%m/%Y} a été clôturé. Son solde est reporté au mois suivant.")
                return redirect("caisse:cash_closing")
        elif request.method == "POST" and existing_closing:
            form.add_error("month", "Ce mois est déjà clôturé.")

    establishment = business
    return render(
        request,
        "caisse/cash_closing.html",
        {
            "form": form,
            "preview": preview,
            "existing_closing": existing_closing,
            "closing_month": closing_month,
            "closings": CashClosing.objects.filter(business=business).select_related("closed_by"),
            "currency_code": establishment.currency_code if establishment else "",
        },
    )


@staff_member_required
def expense_list(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "")
    date_labels = dict(DATE_FILTERS)
    if date_filter not in date_labels:
        date_filter = ""

    outgoing_types = (
        CashMovement.Type.EXPENSE,
        CashMovement.Type.COMMISSION_PAYMENT,
        CashMovement.Type.OTHER_EXPENSE,
    )
    expenses = scope_to_manager(CashMovement.objects.filter(business=business, movement_type__in=outgoing_types), request.user, "recorded_by").select_related(
        "recorded_by", "employee", "wash", "reversal_of"
    ).annotate(
        has_reversal=Exists(CashMovement.objects.filter(business=business, reversal_of_id=OuterRef("pk")))
    )
    date_range = _period_range(date_filter, today)
    if date_range:
        start_date, end_date = date_range
        expenses = expenses.filter(occurred_at__date__gte=start_date, occurred_at__date__lt=end_date)
    if query:
        search = (
            Q(expense_category__icontains=query)
            | Q(description__icontains=query)
            | Q(recorded_by__username__icontains=query)
            | Q(employee__full_name__icontains=query)
            | Q(wash__reference__icontains=query)
        )
        if query.isdigit():
            search |= Q(pk=int(query))
        expenses = expenses.filter(search)

    active_expenses = expenses.filter(is_voided=False)
    today_expenses = scope_to_manager(CashMovement.objects.filter(
        business=business,
        movement_type__in=outgoing_types,
        occurred_at__date=today,
        is_voided=False,
    ), request.user, "recorded_by")
    establishment = business
    return render(
        request,
        "caisse/expense_list.html",
        {
            "expenses": expenses,
            "query": query,
            "date_filter": date_filter,
            "date_filters": DATE_FILTERS,
            "date_filter_label": date_labels[date_filter],
            "expense_count": active_expenses.count(),
            "period_total": active_expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            "today_total": today_expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            "currency_code": establishment.currency_code if establishment else "",
            "can_manage_cash": has_administrator_role(request.user),
            "cancellable_movement_types": outgoing_types,
        },
    )


@staff_member_required
def expense_create(request):
    business = get_business_for_user(request.user)
    form = ExpenseForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        expense = CashMovement.objects.create(
            business=business,
            movement_type=CashMovement.Type.EXPENSE,
            expense_category=form.cleaned_data["expense_category"],
            description=form.cleaned_data["description"],
            amount=form.cleaned_data["amount"],
            payment_method=form.cleaned_data["payment_method"],
            recorded_by=request.user,
        )
        messages.success(request, f"La dépense de {format_money(expense.amount)} a été enregistrée dans la Caisse.")
        return redirect("caisse:depenses")
    return render(request, "caisse/expense_form.html", {"form": form})


@staff_member_required
def expense_detail(request, movement_id):
    business = get_business_for_user(request.user)
    expense = get_object_or_404(
        scope_to_manager(CashMovement.objects.filter(business=business), request.user, "recorded_by").select_related("recorded_by", "voided_by", "employee", "wash", "reversal_of").annotate(
            has_reversal=Exists(CashMovement.objects.filter(business=business, reversal_of_id=OuterRef("pk")))
        ),
        pk=movement_id,
        movement_type__in=(CashMovement.Type.EXPENSE, CashMovement.Type.COMMISSION_PAYMENT, CashMovement.Type.OTHER_EXPENSE),
    )
    reversal = scope_to_manager(CashMovement.objects.filter(business=business, reversal_of=expense), request.user, "recorded_by").first()
    establishment = business
    return render(
        request,
        "caisse/expense_detail.html",
        {
            "expense": expense,
            "reversal": reversal,
            "currency_code": establishment.currency_code if establishment else "",
            "can_manage_cash": has_administrator_role(request.user),
            "cancellable_movement_types": (
                CashMovement.Type.EXPENSE,
                CashMovement.Type.COMMISSION_PAYMENT,
                CashMovement.Type.OTHER_EXPENSE,
            ),
        },
    )


def _washer_balance(employee, business, user=None):
    earned = scope_to_manager(WashLine.objects.filter(
        washer=employee,
        wash__business=business,
        commission_is_voided=False,
    ), user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED).aggregate(total=Sum("commission_amount"))["total"] or Decimal("0.00")
    paid = scope_to_manager(CashMovement.objects.filter(
        business=business,
        employee=employee,
        movement_type=CashMovement.Type.COMMISSION_PAYMENT,
        is_voided=False,
    ), user, "recorded_by").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    return earned, paid, earned - paid


@staff_member_required
def commission_list(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    query = request.GET.get("q", "").strip()
    date_filter = request.GET.get("date", "")
    date_labels = dict(DATE_FILTERS)
    if date_filter not in date_labels:
        date_filter = ""
    date_range = _period_range(date_filter, today)

    earned_lines = scope_to_manager(WashLine.objects.filter(wash__business=business, commission_is_voided=False), request.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED)
    paid_movements = scope_to_manager(CashMovement.objects.filter(
        business=business,
        movement_type=CashMovement.Type.COMMISSION_PAYMENT,
        is_voided=False,
    ), request.user, "recorded_by")
    if date_range:
        start_date, end_date = date_range
        earned_lines = earned_lines.filter(wash__created_at__date__gte=start_date, wash__created_at__date__lt=end_date)
        paid_movements = paid_movements.filter(occurred_at__date__gte=start_date, occurred_at__date__lt=end_date)

    earned_by_employee = _employee_totals(earned_lines, "washer_id", "commission_amount")
    paid_by_employee = _employee_totals(paid_movements.filter(employee__isnull=False), "employee_id", "amount")
    all_earned = _employee_totals(
        scope_to_manager(WashLine.objects.filter(wash__business=business, commission_is_voided=False), request.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED),
        "washer_id",
        "commission_amount",
    )
    all_paid = _employee_totals(
        scope_to_manager(CashMovement.objects.filter(
            business=business,
            movement_type=CashMovement.Type.COMMISSION_PAYMENT,
            employee__isnull=False,
            is_voided=False,
        ), request.user, "recorded_by"),
        "employee_id",
        "amount",
    )

    employees = list(Employee.objects.filter(business=business, role=Employee.Role.WASHER).order_by("full_name"))
    if request.user.groups.filter(name="Gérant").exists() and not has_administrator_role(request.user):
        employees = [employee for employee in employees if earned_by_employee.get(employee.pk) or paid_by_employee.get(employee.pk)]
    for employee in employees:
        employee.earned_in_period = earned_by_employee.get(employee.pk, Decimal("0.00"))
        employee.paid_in_period = paid_by_employee.get(employee.pk, Decimal("0.00"))
        employee.total_earned = all_earned.get(employee.pk, Decimal("0.00"))
        employee.total_paid = all_paid.get(employee.pk, Decimal("0.00"))
        employee.balance_due = employee.total_earned - employee.total_paid

    if query:
        employees = [employee for employee in employees if query.casefold() in employee.full_name.casefold()]

    establishment = business
    currency_code = establishment.currency_code if establishment else ""
    return render(
        request,
        "caisse/commission_list.html",
        {
            "employees": employees,
            "query": query,
            "date_filter": date_filter,
            "date_filters": DATE_FILTERS,
            "date_filter_label": date_labels[date_filter],
            "earned_in_period": sum(earned_by_employee.values(), Decimal("0.00")),
            "paid_in_period": sum(paid_by_employee.values(), Decimal("0.00")),
            "balance_due": sum(all_earned.values(), Decimal("0.00")) - sum(all_paid.values(), Decimal("0.00")),
            "currency_code": currency_code,
        },
    )


@staff_member_required
def commission_detail(request, employee_id):
    business = get_business_for_user(request.user)
    employee = get_object_or_404(Employee, business=business, pk=employee_id, role=Employee.Role.WASHER)
    if request.user.groups.filter(name="Gérant").exists() and not has_administrator_role(request.user):
        has_own_activity = WashLine.objects.filter(wash__business=business, wash__created_by=request.user, washer=employee).exists()
        has_own_payments = CashMovement.objects.filter(business=business, recorded_by=request.user, employee=employee, movement_type=CashMovement.Type.COMMISSION_PAYMENT).exists()
        if not has_own_activity and not has_own_payments:
            raise PermissionDenied
    earned, paid, due = _washer_balance(employee, business, request.user)
    wash_lines = (
        scope_to_manager(WashLine.objects.filter(wash__business=business, washer=employee), request.user, "wash__created_by")
        .select_related("wash", "service")
        .order_by("-wash__created_at")
    )
    payments = scope_to_manager(CashMovement.objects.filter(
        business=business,
        employee=employee,
        movement_type=CashMovement.Type.COMMISSION_PAYMENT,
    ), request.user, "recorded_by").order_by("-occurred_at")
    establishment = business
    return render(
        request,
        "caisse/commission_detail.html",
        {
            "employee": employee,
            "earned_total": earned,
            "paid_total": paid,
            "balance_due": due,
            "wash_lines": wash_lines,
            "payments": payments,
            "currency_code": establishment.currency_code if establishment else "",
            "can_manage_commissions": has_administrator_role(request.user),
        },
    )


@staff_member_required
def commission_payment(request):
    business = get_business_for_user(request.user)
    initial = {}
    employee_id = request.GET.get("employee", "")
    if employee_id.isdigit():
        initial["employee"] = int(employee_id)
    form = CommissionPaymentForm(request.POST if request.method == "POST" else None, initial=initial, business=business, user=request.user)

    if request.method == "POST" and form.is_valid():
        employee = form.cleaned_data["employee"]
        amount = form.cleaned_data["amount"]
        with transaction.atomic():
            _, _, due = _washer_balance(employee, business, request.user)
            if amount > due:
                form.add_error("amount", f"Le solde dû a changé. Montant disponible : {format_money(max(due, Decimal('0.00')))}.")
            else:
                note = form.cleaned_data["description"].strip()
                CashMovement.objects.create(
                    business=business,
                    movement_type=CashMovement.Type.COMMISSION_PAYMENT,
                    amount=amount,
                    payment_method=form.cleaned_data["payment_method"],
                    description=note or f"Commission versée à {employee.full_name}",
                    expense_category="Paiement de commission",
                    employee=employee,
                    recorded_by=request.user,
                )
                messages.success(request, f"Paiement de {format_money(amount)} enregistré pour {employee.full_name}.")
                return redirect("caisse:commission_detail", employee_id=employee.pk)

    employee_balances = {}
    for employee in form.fields["employee"].queryset:
        _, _, due = _washer_balance(employee, business, request.user)
        employee_balances[str(employee.pk)] = str(max(due, Decimal("0.00")))
    return render(
        request,
        "caisse/commission_payment_form.html",
        {"form": form, "employee_balances": employee_balances},
    )


@login_required
def cancel_commission(request, line_id):
    business = get_business_for_user(request.user)
    if not has_administrator_role(request.user):
        raise PermissionDenied
    line = get_object_or_404(scope_to_manager(WashLine.objects.filter(wash__business=business), request.user, "wash__created_by").select_related("wash", "washer"), pk=line_id)
    if line.commission_is_voided or line.wash.status == Wash.Status.CANCELLED or line.commission_amount <= 0:
        messages.info(request, "Cette commission n’est plus active.")
        return redirect("caisse:commission_detail", employee_id=line.washer_id)

    form = CancellationReasonForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        line.commission_is_voided = True
        line.commission_void_reason = form.cleaned_data["reason"].strip()
        line.commission_voided_at = timezone.now()
        line.commission_voided_by = request.user
        line.save(
            update_fields=[
                "commission_is_voided",
                "commission_void_reason",
                "commission_voided_at",
                "commission_voided_by",
            ]
        )
        messages.success(request, f"La commission du lavage #{line.wash_id} a été annulée. La prestation est conservée.")
        return redirect("caisse:commission_detail", employee_id=line.washer_id)

    establishment = business
    return render(
        request,
        "caisse/commission_cancel_confirm.html",
        {"form": form, "line": line, "currency_code": establishment.currency_code if establishment else ""},
    )


@login_required
def cancel_commission_payment(request, payment_id):
    business = get_business_for_user(request.user)
    if not has_administrator_role(request.user):
        raise PermissionDenied
    payment = get_object_or_404(
        CashMovement.objects.filter(business=business).select_related("employee"),
        pk=payment_id,
        movement_type=CashMovement.Type.COMMISSION_PAYMENT,
    )
    if payment.is_voided:
        messages.info(request, "Ce paiement est déjà annulé.")
        return redirect("caisse:commission_detail", employee_id=payment.employee_id)

    form = CancellationReasonForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        reason = form.cleaned_data["reason"].strip()
        with transaction.atomic():
            payment.is_voided = True
            payment.void_reason = reason
            payment.voided_at = timezone.now()
            payment.voided_by = request.user
            payment.save(update_fields=["is_voided", "void_reason", "voided_at", "voided_by"])
            CashMovement.objects.create(
                business=business,
                movement_type=CashMovement.Type.OTHER_INCOME,
                amount=payment.amount,
                payment_method=payment.payment_method,
                description=f"Annulation du paiement de commission #{payment.pk} — {reason}",
                expense_category="Annulation de paiement de commission",
                employee=payment.employee,
                recorded_by=request.user,
                reversal_of=payment,
            )
        messages.success(request, f"Le paiement de {format_money(payment.amount)} a été annulé et contrepassé en caisse.")
        return redirect("caisse:commission_detail", employee_id=payment.employee_id)

    establishment = business
    return render(
        request,
        "caisse/commission_payment_cancel_confirm.html",
        {"form": form, "payment": payment, "currency_code": establishment.currency_code if establishment else ""},
    )
