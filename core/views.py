import math
from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.conf import settings
from core.permissions import get_business_for_user, scope_to_manager, staff_member_required
from django.contrib.auth import authenticate, get_user_model, login, logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import F
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from caisse.models import CashMovement
from core.models import AuditEvent, BusinessProfile, BusinessSubscription, MONTHLY_SUBSCRIPTION_PRICE, RegistrationThrottleBucket, SecurityEvent, SubscriptionPayment, SupportMessage, SupportTicket
from core.security import assign_establishment_administrator, private_identifier_digest, registration_address_digest
from lavages.models import Wash, WashLine
from .forms import LoginForm, OwnerRegistrationForm, SubscriptionPaymentDeclarationForm, SupportMessageForm, SupportTicketForm
from .models import AccountProfile
from .permissions import owner_only


SECTIONS = {
    "lavages": ("Lavages", "La liste et l’enregistrement des lavages seront disponibles ici."),
    "services": ("Services", "Le catalogue des services et leurs tarifs sera disponible ici."),
    "commissions": ("Commissions", "Le suivi des commissions des laveurs sera disponible ici."),
    "personnel": ("Personnel", "La gestion du personnel sera disponible ici."),
    "caisse": ("Caisses", "Le suivi des mouvements et des soldes de caisse sera disponible ici."),
    "depenses": ("Dépenses", "Enregistrer, rechercher et consulter les dépenses de l’établissement."),
    "rapports": ("Rapports", "Consulter les résultats journaliers, mensuels et par période."),
    "clients": ("Clients et véhicules", "Les fiches clients et véhicules seront disponibles ici."),
}


@staff_member_required
def dashboard(request):
    if request.user.is_superuser:
        return operator_dashboard(request)
    today = timezone.localdate()
    period_choices = (
        ("today", "Aujourd’hui"),
        ("this_week", "Semaine en cours"),
        ("last_week", "Semaine passée"),
        ("this_month", "Ce mois-ci"),
        ("last_month", "Mois passé"),
        ("custom", "Période personnalisée"),
    )
    period = request.GET.get("period", "today")
    if period not in dict(period_choices):
        period = "today"
    week_start = today - timedelta(days=today.weekday())
    period_ranges = {
        "today": (today, today + timedelta(days=1)),
        "this_week": (week_start, week_start + timedelta(days=7)),
        "last_week": (week_start - timedelta(days=7), week_start),
        "this_month": (today.replace(day=1), today + timedelta(days=1)),
    }
    if period == "last_month":
        month_end = today.replace(day=1)
        period_ranges[period] = ((month_end - timedelta(days=1)).replace(day=1), month_end)
    if period == "custom":
        try:
            start_date = date.fromisoformat(request.GET.get("start_date", ""))
            end_date = date.fromisoformat(request.GET.get("end_date", ""))
            if start_date > end_date:
                raise ValueError
            period_ranges[period] = (start_date, end_date + timedelta(days=1))
        except (TypeError, ValueError):
            period = "today"
    start_date, end_exclusive = period_ranges[period]
    end_date = end_exclusive - timedelta(days=1)

    business = get_business_for_user(request.user)
    washes = scope_to_manager(Wash.objects.filter(business=business, created_at__date__gte=start_date, created_at__date__lt=end_exclusive), request.user, "created_by")
    active_washes = washes.exclude(status=Wash.Status.CANCELLED)
    movements = scope_to_manager(CashMovement.objects.filter(
        business=business,
        occurred_at__date__gte=start_date,
        occurred_at__date__lt=end_exclusive,
        is_voided=False,
    ), request.user, "recorded_by")
    receipts = movements.filter(movement_type=CashMovement.Type.WASH_PAYMENT).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    expenses = movements.filter(movement_type=CashMovement.Type.EXPENSE).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    period_lines = scope_to_manager(WashLine.objects.filter(
        wash__business=business,
        wash__created_at__date__gte=start_date,
        wash__created_at__date__lt=end_exclusive,
    ), request.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED)
    commission_lines = period_lines.filter(commission_is_voided=False)
    commissions = sum(commission_lines.values_list("commission_amount", flat=True), Decimal("0"))

    # Chart periods are independent of the summary cards.
    chart_choices = (
        ("today", "Aujourd’hui"),
        ("7days", "7 derniers jours"),
        ("30days", "30 derniers jours"),
        ("this_week", "Semaine en cours"),
        ("last_week", "Semaine passée"),
        ("this_month", "Ce mois-ci"),
        ("last_month", "Mois passé"),
    )

    def chart_bounds(key):
        if key == "30days":
            return today - timedelta(days=29), today + timedelta(days=1)
        if key == "this_week":
            return week_start, week_start + timedelta(days=7)
        if key == "last_week":
            return week_start - timedelta(days=7), week_start
        if key == "this_month":
            return today.replace(day=1), today + timedelta(days=1)
        if key == "last_month":
            month_end = today.replace(day=1)
            return (month_end - timedelta(days=1)).replace(day=1), month_end
        return today - timedelta(days=6), today + timedelta(days=1)

    revenue_period = request.GET.get("revenue_period", "7days")
    service_period = request.GET.get("service_period", "7days")
    washer_period = request.GET.get("washer_period", period if period != "custom" else "7days")
    if revenue_period not in dict(chart_choices):
        revenue_period = "7days"
    if service_period not in dict(chart_choices):
        service_period = "7days"
    if washer_period not in dict(chart_choices):
        washer_period = "7days"

    def day_list(bounds):
        first, after_last = bounds
        return [first + timedelta(days=index) for index in range((after_last - first).days)]

    revenue_days = day_list(chart_bounds(revenue_period))
    revenue_by_day = {
        row["occurred_at__date"]: row["total"] or Decimal("0")
        for row in scope_to_manager(CashMovement.objects.filter(
            business=business,
            movement_type=CashMovement.Type.WASH_PAYMENT,
            is_voided=False,
            occurred_at__date__gte=revenue_days[0],
            occurred_at__date__lt=revenue_days[-1] + timedelta(days=1),
        ), request.user, "recorded_by").values("occurred_at__date").annotate(total=Sum("amount"))
    } if revenue_days else {}
    revenue_values = [revenue_by_day.get(day, Decimal("0")) for day in revenue_days]
    chart_width, chart_height, padding = 700, 220, 28
    max_revenue = max(revenue_values, default=Decimal("0")) or Decimal("1")
    coordinates = []
    for index, value in enumerate(revenue_values):
        x = padding + (chart_width - 2 * padding) * index / max(len(revenue_values) - 1, 1)
        y = chart_height - padding - float(value / max_revenue) * (chart_height - 2 * padding)
        coordinates.append((round(x, 1), round(y, 1)))
    line_path = " ".join(f"{x},{y}" for x, y in coordinates)

    service_start, service_end = chart_bounds(service_period)
    # Sum each line's unit price multiplied by its quantity.
    service_totals = {}
    for row in scope_to_manager(WashLine.objects.filter(
        wash__business=business,
        wash__created_at__date__gte=service_start,
        wash__created_at__date__lt=service_end,
    ), request.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED).values("service_name", "unit_price", "quantity"):
        service_totals[row["service_name"]] = service_totals.get(row["service_name"], Decimal("0")) + row["unit_price"] * row["quantity"]
    service_rows = sorted(service_totals.items(), key=lambda item: (-item[1], item[0]))
    service_total = sum((amount for _, amount in service_rows), Decimal("0"))
    palette = ("#0e69e9", "#18ae70", "#f2b900", "#9274ec", "#16a4cf", "#f07b45")
    pie_segments = []
    angle = -math.pi / 2
    for index, (name, amount) in enumerate(service_rows):
        fraction = float(amount / service_total) if service_total else 0
        next_angle = angle + fraction * 2 * math.pi
        if fraction >= 0.9999:
            path = "M 100 100 L 100 10 A 90 90 0 1 1 99.99 10 Z"
        else:
            x1, y1 = 100 + 90 * math.cos(angle), 100 + 90 * math.sin(angle)
            x2, y2 = 100 + 90 * math.cos(next_angle), 100 + 90 * math.sin(next_angle)
            large_arc = 1 if fraction > 0.5 else 0
            path = f"M 100 100 L {x1:.2f} {y1:.2f} A 90 90 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z"
        pie_segments.append({"name": name, "amount": amount, "color": palette[index % len(palette)], "path": path})
        angle = next_angle

    washer_start, washer_end = chart_bounds(washer_period)
    washer_lines = scope_to_manager(WashLine.objects.filter(
        wash__business=business,
        wash__created_at__date__gte=washer_start,
        wash__created_at__date__lt=washer_end,
    ), request.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED)
    washer_rows = list(washer_lines.values("washer_id", "washer__full_name").annotate(wash_count=Count("wash_id", distinct=True)).order_by("-wash_count", "washer__full_name"))
    max_washer_count = max((row["wash_count"] for row in washer_rows), default=0) or 1
    latest_washes = active_washes.select_related("customer", "vehicle").prefetch_related("lines").order_by("-created_at")[:7]
    establishment = business
    waiting_count = scope_to_manager(Wash.objects.filter(business=business, status=Wash.Status.WAITING), request.user, "created_by").count()

    return render(request, "core/dashboard.html", {
        "period_choices": period_choices,
        "period": period,
        "start_date": start_date,
        "end_date": end_date,
        "period_label": dict(period_choices).get(period, "Aujourd’hui"),
        "wash_count": active_washes.count(),
        "receipts": receipts,
        "commissions": commissions,
        "expenses": expenses,
        "profit": receipts - commissions - expenses,
        "currency_code": establishment.currency_code if establishment else "",
        "waiting_count": waiting_count,
        "chart_choices": chart_choices,
        "revenue_period": revenue_period,
        "service_period": service_period,
        "washer_period": washer_period,
        "washer_period_label": dict(chart_choices).get(washer_period, dict(period_choices).get(washer_period, "Aujourd’hui")),
        "revenue_days": zip(revenue_days, revenue_values, coordinates),
        "line_path": line_path,
        "revenue_max": max_revenue,
        "pie_segments": pie_segments,
        "service_total": service_total,
        "washer_rows": washer_rows,
        "max_washer_count": max_washer_count,
        "latest_washes": latest_washes,
    })


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("core:login")


def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("core:dashboard")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip()
        account = get_user_model().objects.filter(email__iexact=email, is_staff=True).order_by("pk").first()
        if account is None:
            account = get_user_model().objects.filter(username__iexact=email, is_staff=True).order_by("pk").first()
        user = authenticate(request, username=account.get_username(), password=form.cleaned_data["password"]) if account else None
        if user and user.is_active and user.is_staff:
            login(request, user)
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect("core:dashboard")
        try:
            SecurityEvent.objects.create(
                kind=SecurityEvent.Kind.LOGIN_FAILED,
                address_digest=registration_address_digest(request.META.get("REMOTE_ADDR", "")),
                identifier_digest=private_identifier_digest(email),
            )
        except OperationalError:
            pass  # The security-event table is created by the pending core migration.
        form.add_error(None, "Adresse e-mail ou mot de passe incorrect.")
    return render(request, "core/login.html", {"form": form, "next": request.GET.get("next", "")})


def owner_registration(request):
    form = OwnerRegistrationForm(request.POST or None, request.FILES or None)
    blocked = False
    if request.method == "POST":
        now = timezone.now()
        bucket_start = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
        digest = registration_address_digest(request.META.get("REMOTE_ADDR", ""))
        try:
            with transaction.atomic():
                bucket, created = RegistrationThrottleBucket.objects.get_or_create(
                    address_digest=digest, bucket_start=bucket_start,
                    defaults={"attempt_count": 1},
                )
                if not created:
                    RegistrationThrottleBucket.objects.filter(pk=bucket.pk).update(attempt_count=F("attempt_count") + 1)
                    bucket.refresh_from_db(fields=("attempt_count",))
                blocked = bucket.attempt_count > 5
        except IntegrityError:
            # A simultaneous first request may win the unique bucket insert.
            RegistrationThrottleBucket.objects.filter(address_digest=digest, bucket_start=bucket_start).update(attempt_count=F("attempt_count") + 1)
            blocked = RegistrationThrottleBucket.objects.filter(address_digest=digest, bucket_start=bucket_start, attempt_count__gt=5).exists()
        RegistrationThrottleBucket.objects.filter(bucket_start__lt=now - timedelta(days=1)).delete()
        if blocked:
            try:
                SecurityEvent.objects.create(
                    kind=SecurityEvent.Kind.REGISTRATION_THROTTLED,
                    address_digest=digest,
                )
            except OperationalError:
                pass
            form.add_error(None, "Trop de tentatives d’inscription. Réessaie dans quelques minutes.")
    if request.method == "POST" and not blocked and form.is_valid():
        User = get_user_model()
        try:
            with transaction.atomic():
                owner = User.objects.create_user(
                    username=form.cleaned_data["email"],
                    email=form.cleaned_data["email"],
                    password=form.cleaned_data["password1"],
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data["last_name"],
                    is_staff=True,
                    is_superuser=False,
                )
                business = BusinessProfile.objects.create(
                    owner=owner,
                    name=form.cleaned_data["business_name"],
                    logo=form.cleaned_data.get("logo"),
                    address=form.cleaned_data["address"],
                    phone=form.cleaned_data["business_phone"],
                    currency_code=form.cleaned_data["currency_code"].strip().upper(),
                    receipt_footer=form.cleaned_data["receipt_footer"],
                )
                AccountProfile.objects.create(user=owner, phone=form.cleaned_data["owner_phone"], business=business)
                assign_establishment_administrator(owner)
                now = timezone.now()
                BusinessSubscription.objects.create(
                    business=business,
                    trial_started_at=now,
                    trial_ends_at=now + timedelta(days=7),
                )
        except Exception:
            form.add_error(None, "L’inscription n’a pas pu être enregistrée. Vérifie les informations et réessaie.")
        else:
            messages.success(request, "Établissement inscrit. Connecte-toi avec ton adresse e-mail et ton mot de passe.")
            return redirect("core:login")
    return render(request, "core/owner_registration.html", {"form": form})


@staff_member_required
def subscription_page(request):
    business = get_business_for_user(request.user)
    if business.is_legacy:
        return redirect("core:dashboard")
    subscription = BusinessSubscription.objects.filter(business=business).first()
    if subscription is None:
        messages.error(request, "L’abonnement de cet établissement n’est pas encore initialisé. Contacte l’assistance.")
        return redirect("core:dashboard")

    is_owner = business.owner_id == request.user.pk
    form = SubscriptionPaymentDeclarationForm(request.POST or None)
    if request.method == "POST":
        if not is_owner:
            return redirect("core:subscription")
        if form.is_valid():
            has_pending = subscription.payments.filter(status=SubscriptionPayment.Status.PENDING).exists()
            if has_pending:
                form.add_error(None, "Un paiement est déjà en attente de vérification.")
            else:
                SubscriptionPayment.objects.create(
                    subscription=subscription,
                    amount=MONTHLY_SUBSCRIPTION_PRICE,
                    transaction_reference=form.cleaned_data["transaction_reference"].strip(),
                )
                messages.success(request, "Le paiement a été signalé. L’accès complet sera rétabli après vérification.")
                return redirect("core:subscription")
    return render(request, "core/subscription.html", {
        "business": business,
        "subscription": subscription,
        "subscription_status": subscription.status,
        "subscription_status_label": dict(BusinessSubscription.Status.choices)[subscription.status],
        "monthly_price": MONTHLY_SUBSCRIPTION_PRICE,
        "wave_payment_phone": settings.WAVE_PAYMENT_PHONE,
        "wave_payment_name": settings.WAVE_PAYMENT_NAME,
        "wave_payment_tel": ''.join(character for character in settings.WAVE_PAYMENT_PHONE if character.isdigit() or character == '+'),
        "form": form,
        "is_owner": is_owner,
        "pending_payment": subscription.payments.filter(status=SubscriptionPayment.Status.PENDING).exists(),
        "payments": subscription.payments.all()[:20],
    })


@staff_member_required
def operator_subscriptions(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    subscriptions = list(
        BusinessSubscription.objects.select_related("business", "business__owner")
        .filter(business__is_legacy=False)
        .order_by("trial_ends_at")
    )
    for subscription in subscriptions:
        subscription.current_status = subscription.status
        subscription.current_status_label = dict(BusinessSubscription.Status.choices)[subscription.status]
    counts = {
        status: sum(subscription.current_status == status for subscription in subscriptions)
        for status, _ in BusinessSubscription.Status.choices
    }
    status_filter = request.GET.get("status", "")
    search = request.GET.get("q", "").strip()
    if status_filter in dict(BusinessSubscription.Status.choices):
        subscriptions = [item for item in subscriptions if item.current_status == status_filter]
    if search:
        needle = search.casefold()
        subscriptions = [item for item in subscriptions if needle in item.business.name.casefold() or needle in (item.business.owner.email if item.business.owner else "").casefold()]
    pending_payments = SubscriptionPayment.objects.select_related(
        "subscription__business", "subscription__business__owner"
    ).filter(status=SubscriptionPayment.Status.PENDING)
    return render(request, "core/operator_subscriptions.html", {
        "subscriptions": subscriptions,
        "counts": counts,
        "pending_payments": pending_payments,
        "monthly_price": MONTHLY_SUBSCRIPTION_PRICE,
        "status_filter": status_filter,
        "search": search,
        "status_choices": BusinessSubscription.Status.choices,
    })


@staff_member_required
@require_POST
def operator_payment_action(request, payment_id):
    if not request.user.is_superuser:
        raise PermissionDenied
    payment = get_object_or_404(SubscriptionPayment, pk=payment_id)
    action = request.POST.get("action")
    if payment.status != SubscriptionPayment.Status.PENDING:
        messages.info(request, "Ce paiement a déjà été traité.")
    elif action == "confirm":
        if payment.confirm(request.user):
            messages.success(request, "Paiement confirmé ; l’abonnement a été activé ou renouvelé.")
    elif action == "reject":
        payment.status = SubscriptionPayment.Status.REJECTED
        payment.save(update_fields=("status",))
        messages.warning(request, "Paiement marqué comme refusé. Le propriétaire peut déclarer une nouvelle transaction.")
    else:
        messages.error(request, "Action non reconnue.")
    return redirect("core:operator_subscriptions")


@staff_member_required
def operator_dashboard(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    today = timezone.localdate()
    seven_days_ago = today - timedelta(days=6)
    businesses = BusinessProfile.objects.filter(is_legacy=False)
    subscriptions = list(BusinessSubscription.objects.select_related("business").filter(business__is_legacy=False))
    statuses = [subscription.status for subscription in subscriptions]
    wash_base = Wash.objects.filter(business__is_legacy=False).exclude(status=Wash.Status.CANCELLED)
    confirmed = SubscriptionPayment.objects.filter(status=SubscriptionPayment.Status.CONFIRMED)
    monthly_income = confirmed.filter(created_at__date__gte=today.replace(day=1)).aggregate(total=Sum("amount"))["total"] or 0
    today_washes = wash_base.filter(created_at__date=today).count()
    all_washes = wash_base.count()
    open_support = SupportTicket.objects.exclude(status=SupportTicket.Status.CLOSED).count()
    security_week = SecurityEvent.objects.filter(occurred_at__date__gte=seven_days_ago)
    recent_audit = AuditEvent.objects.select_related("actor", "business")[:12]
    recent_security = security_week[:10]

    wash_by_day = {
        row["created_at__date"]: row["total"]
        for row in wash_base.filter(created_at__date__gte=seven_days_ago).values("created_at__date").annotate(total=Count("id"))
    }
    income_by_day = {
        row["created_at__date"]: row["total"] or 0
        for row in confirmed.filter(created_at__date__gte=seven_days_ago).values("created_at__date").annotate(total=Sum("amount"))
    }
    chart_days = [seven_days_ago + timedelta(days=index) for index in range(7)]
    wash_values = [wash_by_day.get(day, 0) for day in chart_days]
    income_values = [income_by_day.get(day, 0) for day in chart_days]

    def chart_points(values):
        top = max(values, default=0) or 1
        return " ".join(f"{20 + index * 110},{110 - (value / top) * 90:.1f}" for index, value in enumerate(values))

    return render(request, "core/operator_dashboard.html", {
        "business_count": businesses.count(),
        "wash_count": all_washes,
        "today_washes": today_washes,
        "monthly_income": monthly_income,
        "pending_payment_count": SubscriptionPayment.objects.filter(status=SubscriptionPayment.Status.PENDING).count(),
        "trial_count": statuses.count(BusinessSubscription.Status.TRIAL),
        "active_count": statuses.count(BusinessSubscription.Status.ACTIVE),
        "grace_count": statuses.count(BusinessSubscription.Status.GRACE),
        "readonly_count": statuses.count(BusinessSubscription.Status.READ_ONLY),
        "security_week_count": security_week.count(),
        "failed_login_count": security_week.filter(kind=SecurityEvent.Kind.LOGIN_FAILED).count(),
        "open_support_count": open_support,
        "recent_audit": recent_audit,
        "recent_security": recent_security,
        "chart_days": zip(chart_days, wash_values, income_values),
        "wash_points": chart_points(wash_values),
        "income_points": chart_points(income_values),
    })


@staff_member_required
def operator_audit(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    return render(request, "core/operator_audit.html", {
        "audit_events": AuditEvent.objects.select_related("actor", "business")[:250],
        "security_events": SecurityEvent.objects.all()[:250],
        "failed_logins": SecurityEvent.objects.filter(kind=SecurityEvent.Kind.LOGIN_FAILED).count(),
    })


@staff_member_required
def support_center(request):
    if request.user.is_superuser:
        return redirect("core:operator_support")
    business = get_business_for_user(request.user)
    form = SupportTicketForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            ticket = SupportTicket.objects.create(
                business=business,
                created_by=request.user,
                category=form.cleaned_data["category"],
                subject=form.cleaned_data["subject"],
            )
            SupportMessage.objects.create(
                ticket=ticket,
                sender=request.user,
                sender_type=SupportMessage.SenderType.CUSTOMER,
                body=form.cleaned_data["body"],
            )
        messages.success(request, "Ta demande a été envoyée au service client AutoLav.")
        return redirect("core:support_ticket", ticket_id=ticket.pk)
    return render(request, "core/support_center.html", {
        "form": form,
        "tickets": SupportTicket.objects.filter(business=business).prefetch_related("messages"),
        "base_template": "base.html",
    })


@staff_member_required
def support_ticket_detail(request, ticket_id):
    if request.user.is_superuser:
        return redirect("core:operator_support_detail", ticket_id=ticket_id)
    business = get_business_for_user(request.user)
    ticket = get_object_or_404(SupportTicket, pk=ticket_id, business=business)
    form = SupportMessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        SupportMessage.objects.create(ticket=ticket, sender=request.user, sender_type=SupportMessage.SenderType.CUSTOMER, body=form.cleaned_data["body"])
        ticket.status = SupportTicket.Status.OPEN
        ticket.save(update_fields=("status", "updated_at"))
        messages.success(request, "Ton message a été ajouté à la demande.")
        return redirect("core:support_ticket", ticket_id=ticket.pk)
    return render(request, "core/support_ticket.html", {"ticket": ticket, "messages_thread": ticket.messages.select_related("sender"), "form": form, "operator": False, "base_template": "base.html"})


@staff_member_required
def operator_support(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    tickets = SupportTicket.objects.select_related("business", "created_by").prefetch_related("messages")
    status_filter = request.GET.get("status", "")
    if status_filter in dict(SupportTicket.Status.choices):
        tickets = tickets.filter(status=status_filter)
    return render(request, "core/operator_support.html", {
        "tickets": tickets,
        "status_filter": status_filter,
        "status_choices": SupportTicket.Status.choices,
    })


@staff_member_required
def operator_support_detail(request, ticket_id):
    if not request.user.is_superuser:
        raise PermissionDenied
    ticket = get_object_or_404(SupportTicket.objects.select_related("business", "created_by"), pk=ticket_id)
    form = SupportMessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        SupportMessage.objects.create(ticket=ticket, sender=request.user, sender_type=SupportMessage.SenderType.OPERATOR, body=form.cleaned_data["body"])
        ticket.status = SupportTicket.Status.ANSWERED
        ticket.save(update_fields=("status", "updated_at"))
        messages.success(request, "La réponse a été envoyée à l’établissement.")
        return redirect("core:operator_support_detail", ticket_id=ticket.pk)
    return render(request, "core/support_ticket.html", {"ticket": ticket, "messages_thread": ticket.messages.select_related("sender"), "form": form, "operator": True, "base_template": "core/operator_base.html"})


@owner_only
def manager_create(request):
    return redirect("/personnel/nouveau/?role=manager")


def password_change(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect("core:login")
    form = PasswordChangeForm(user=request.user, data=request.POST or None)
    for field_name, field in form.fields.items():
        field.widget.attrs.update({"class": "form-control", "required": True})
        field.widget.attrs.setdefault("autocomplete", "current-password" if field_name == "old_password" else "new-password")
    if request.method == "POST" and form.is_valid():
        user = form.save()
        AccountProfile.objects.filter(user=user).update(password_change_required=False)
        update_session_auth_hash(request, user)
        messages.success(request, "Ton mot de passe a été modifié.")
        return redirect("core:dashboard")
    return render(request, "core/password_change.html", {
        "form": form,
        "base_template": "core/operator_base.html" if request.user.is_superuser else "base.html",
    })


@staff_member_required
def section_page(request, section):
    title, description = SECTIONS[section]
    return render(
        request,
        "core/section_placeholder.html",
        {"section_title": title, "section_description": description},
    )
