from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from core.permissions import get_business_for_user, scope_to_manager, staff_member_required
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from caisse.models import CashMovement
from core.money import format_money
from lavages.models import Wash, WashLine

from .forms import ReportPeriodForm


def _period_bounds(request, today):
    initial = {"period": "today", "start_date": today, "end_date": today}
    if not request.GET:
        form = ReportPeriodForm(initial=initial)
        return form, today, today, "Aujourd’hui"

    form = ReportPeriodForm(request.GET)
    if not form.is_valid():
        return form, today, today, "Aujourd’hui"

    period = form.cleaned_data["period"]
    if period == "today":
        start_date = end_date = today
        label = "Aujourd’hui"
    elif period == "this_month":
        start_date = today.replace(day=1)
        end_date = today
        label = f"Du {start_date:%d/%m/%Y} au {end_date:%d/%m/%Y}"
    elif period == "last_month":
        month_end = today.replace(day=1) - timedelta(days=1)
        start_date = month_end.replace(day=1)
        end_date = month_end
        label = f"Du {start_date:%d/%m/%Y} au {end_date:%d/%m/%Y}"
    else:
        start_date = form.cleaned_data["start_date"]
        end_date = form.cleaned_data["end_date"]
        label = f"Du {start_date:%d/%m/%Y} au {end_date:%d/%m/%Y}"
    return form, start_date, end_date, label


def _money_text(value, currency_code):
    return format_money(value or Decimal("0.00"), currency_code)


def _paragraph(value, style):
    from reportlab.platypus import Paragraph

    text = escape(str(value or "—")).replace("—", "-").replace("–", "-").replace("‑", "-")
    return Paragraph(text.replace("\n", "<br/>"), style)


def _reports_pdf(report):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, String
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="Rapport d’activité AutoLav",
    )
    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    heading_style = styles["Heading2"]
    meta_style = ParagraphStyle("ReportMeta", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#52616b"))
    cell_style = ParagraphStyle("ReportCell", parent=styles["Normal"], fontSize=8, leading=10)
    header_style = ParagraphStyle("ReportHeader", parent=cell_style, fontName="Helvetica-Bold", textColor=colors.white)

    story = [Paragraph("Rapport d’activité - AutoLav", title_style), Paragraph(report["period_label"], meta_style), Spacer(1, 4 * mm)]

    summary_rows = [
        ("Lavages enregistrés", str(report["wash_count"])),
        ("Chiffre d’affaires des services", _money_text(report["service_revenue"], report["currency_code"])),
        ("Encaissements clients", _money_text(report["customer_receipts"], report["currency_code"])),
        ("Commissions gagnées", _money_text(report["commission_earned"], report["currency_code"])),
        ("Commissions payées", _money_text(report["commission_paid"], report["currency_code"])),
        ("Dépenses enregistrées", _money_text(report["expenses_total"], report["currency_code"])),
        ("Bénéfice estimé", _money_text(report["estimated_profit"], report["currency_code"])),
    ]
    summary_table = Table(
        [[_paragraph(label, cell_style), _paragraph(value, cell_style)] for label, value in summary_rows],
        colWidths=[100 * mm, 70 * mm],
    )
    summary_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d5dde3")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4f7f9")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([Paragraph("Synthèse financière", heading_style), summary_table, Spacer(1, 5 * mm)])

    chart = Drawing(260 * mm, 70 * mm)
    chart_values = report["chart_values"]
    if chart_values:
        all_values = [point[key] for point in chart_values for key in ("expenses", "profit")] + [Decimal("0.00")]
        value_min, value_max = min(all_values), max(all_values)
        if value_min == value_max:
            value_min -= Decimal("0.50")
            value_max += Decimal("0.50")
        else:
            padding = (value_max - value_min) * Decimal("0.08")
            value_min -= padding
            value_max += padding
        plot_left, plot_right = 27 * mm, 255 * mm
        plot_bottom, plot_top = 14 * mm, 62 * mm
        plot_width, plot_height = plot_right - plot_left, plot_top - plot_bottom
        for tick_index in range(5):
            value = value_max - (value_max - value_min) * Decimal(tick_index) / Decimal("4")
            y = plot_top - plot_height * tick_index / 4
            chart.add(Line(plot_left, y, plot_right, y, strokeColor=colors.HexColor("#e6edf7"), strokeWidth=0.5))
            chart.add(String(0, y - 2, str(int(value)), fontName="Helvetica", fontSize=6, fillColor=colors.HexColor("#63718d")))

        def chart_points(key):
            total = max(len(chart_values) - 1, 1)
            points = []
            for index, point in enumerate(chart_values):
                x = plot_left + (plot_width / 2 if len(chart_values) == 1 else plot_width * index / total)
                y = plot_bottom + float((point[key] - value_min) / (value_max - value_min)) * plot_height
                points.append((x, y))
            return points

        expense_points = chart_points("expenses")
        profit_points = chart_points("profit")
        expense_color = colors.HexColor("#dc3545")
        profit_color = colors.HexColor("#07966c")
        if len(expense_points) > 1:
            chart.add(PolyLine([coordinate for point in expense_points for coordinate in point], strokeColor=expense_color, strokeWidth=1.8))
            chart.add(PolyLine([coordinate for point in profit_points for coordinate in point], strokeColor=profit_color, strokeWidth=1.8))
        for x, y in expense_points:
            chart.add(Circle(x, y, 2, fillColor=colors.white, strokeColor=expense_color, strokeWidth=1.2))
        for x, y in profit_points:
            chart.add(Circle(x, y, 2, fillColor=colors.white, strokeColor=profit_color, strokeWidth=1.2))
        for index, tick in enumerate(report["chart_x_ticks"]):
            if len(chart_values) == 1:
                x = plot_left + plot_width / 2
            else:
                data_index = next((point_index for point_index, point in enumerate(chart_values) if point["label"] == tick["label"] and abs(point["x"] - tick["x"]) < 0.01), 0)
                x = plot_left + plot_width * data_index / (len(chart_values) - 1)
            chart.add(String(x, 3 * mm, tick["label"], fontName="Helvetica", fontSize=6, fillColor=colors.HexColor("#63718d"), textAnchor="middle"))
        chart.add(Line(175 * mm, 67 * mm, 183 * mm, 67 * mm, strokeColor=expense_color, strokeWidth=2))
        chart.add(String(185 * mm, 65 * mm, "Dépenses", fontName="Helvetica", fontSize=7, fillColor=colors.HexColor("#263657")))
        chart.add(Line(215 * mm, 67 * mm, 223 * mm, 67 * mm, strokeColor=profit_color, strokeWidth=2))
        chart.add(String(225 * mm, 65 * mm, "Bénéfice estimé", fontName="Helvetica", fontSize=7, fillColor=colors.HexColor("#263657")))
    story.extend([
        Paragraph("Évolution des dépenses et du bénéfice", heading_style),
        chart,
        Paragraph("Bénéfice estimé = encaissements clients - commissions gagnées - dépenses.", meta_style),
        Spacer(1, 5 * mm),
    ])

    def add_table(title, headers, data, widths):
        story.append(Paragraph(title, heading_style))
        rows = [[_paragraph(value, header_style) for value in headers]]
        if data:
            rows.extend([[_paragraph(value, cell_style) for value in row] for row in data])
        else:
            rows.append([_paragraph("Aucune donnée pour cette période.", cell_style)] + [""] * (len(headers) - 1))
        table = Table(rows, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18364a")),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d5dde3")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7f9")]),
        ]))
        if not data:
            table.setStyle(TableStyle([("SPAN", (0, 1), (-1, 1))]))
        story.extend([table, Spacer(1, 5 * mm)])

    add_table(
        "Résultats par service",
        ("Service", "Quantité", "Lavages", "Chiffre d’affaires"),
        [
            (row["service_name"], str(row["quantity"]), str(row["wash_count"]), _money_text(row["revenue"], report["currency_code"]))
            for row in report["services"]
        ],
        [90 * mm, 35 * mm, 35 * mm, 70 * mm],
    )
    add_table(
        "Activité par laveur",
        ("Laveur", "Lavages", "Services réalisés", "Commissions gagnées"),
        [
            (row["washer__full_name"], str(row["wash_count"]), str(row["quantity"]), _money_text(row["commission"], report["currency_code"]))
            for row in report["washers"]
        ],
        [80 * mm, 35 * mm, 50 * mm, 65 * mm],
    )
    add_table(
        "Encaissements par moyen de paiement",
        ("Moyen de paiement", "Nombre", "Montant encaissé"),
        [
            (row["payment_method_label"], str(row["count"]), _money_text(row["total"], report["currency_code"]))
            for row in report["payment_methods"]
        ],
        [80 * mm, 45 * mm, 70 * mm],
    )

    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#52616b"))
        canvas.drawString(14 * mm, 8 * mm, f"Généré le {timezone.localtime().strftime('%d/%m/%Y %H:%M')}")
        canvas.drawRightString(landscape(A4)[0] - 14 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="rapport-autolav-{report["start_date"]:%Y%m%d}-{report["end_date"]:%Y%m%d}.pdf"'
    return response


@staff_member_required
def index(request):
    business = get_business_for_user(request.user)
    today = timezone.localdate()
    form, start_date, end_date, period_label = _period_bounds(request, today)
    end_exclusive = end_date + timedelta(days=1)
    period_days = [start_date + timedelta(days=offset) for offset in range((end_date - start_date).days + 1)]
    daily_totals = {
        day: {"receipts": Decimal("0.00"), "commissions": Decimal("0.00"), "expenses": Decimal("0.00")}
        for day in period_days
    }
    active_washes = scope_to_manager(Wash.objects.filter(
        business=business,
        created_at__date__gte=start_date,
        created_at__date__lt=end_exclusive,
    ), request.user, "created_by").exclude(status=Wash.Status.CANCELLED)
    lines = scope_to_manager(WashLine.objects.filter(
        wash__business=business,
        wash__created_at__date__gte=start_date,
        wash__created_at__date__lt=end_exclusive,
    ), request.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED)

    wash_count = active_washes.count()
    line_records = lines.values(
        "wash_id",
        "service_name",
        "quantity",
        "unit_price",
        "wash__created_at",
        "washer_id",
        "washer__full_name",
        "commission_amount",
        "commission_is_voided",
    )
    service_groups = {}
    washer_groups = {}
    service_revenue = Decimal("0.00")
    commission_earned = Decimal("0.00")
    for line in line_records:
        line_total = line["unit_price"] * line["quantity"]
        wash_day = timezone.localtime(line["wash__created_at"]).date()
        service = service_groups.setdefault(
            line["service_name"],
            {"service_name": line["service_name"], "quantity": 0, "wash_count": 0, "wash_ids": set(), "revenue": Decimal("0.00")},
        )
        service["quantity"] += line["quantity"]
        service["revenue"] += line_total
        if line["wash_id"] not in service["wash_ids"]:
            service["wash_ids"].add(line["wash_id"])
            service["wash_count"] += 1

        washer = washer_groups.setdefault(
            line["washer_id"],
            {
                "washer__full_name": line["washer__full_name"],
                "quantity": 0,
                "wash_count": 0,
                "wash_ids": set(),
                "commission": Decimal("0.00"),
            },
        )
        washer["quantity"] += line["quantity"]
        if line["wash_id"] not in washer["wash_ids"]:
            washer["wash_ids"].add(line["wash_id"])
            washer["wash_count"] += 1
        if not line["commission_is_voided"]:
            washer["commission"] += line["commission_amount"]
            commission_earned += line["commission_amount"]
            daily_totals[wash_day]["commissions"] += line["commission_amount"]

        service_revenue += line_total

    services = sorted(service_groups.values(), key=lambda row: (-row["revenue"], row["service_name"]))
    washers = sorted(washer_groups.values(), key=lambda row: row["washer__full_name"])

    customer_receipts = scope_to_manager(CashMovement.objects.filter(
        business=business,
        movement_type=CashMovement.Type.WASH_PAYMENT,
        occurred_at__date__gte=start_date,
        occurred_at__date__lt=end_exclusive,
        is_voided=False,
    ), request.user, "recorded_by")
    receipts_total = customer_receipts.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    for movement in customer_receipts.values("occurred_at", "amount"):
        receipt_day = timezone.localtime(movement["occurred_at"]).date()
        daily_totals[receipt_day]["receipts"] += movement["amount"]
    paid_commissions = scope_to_manager(CashMovement.objects.filter(
        business=business,
        movement_type=CashMovement.Type.COMMISSION_PAYMENT,
        occurred_at__date__gte=start_date,
        occurred_at__date__lt=end_exclusive,
        is_voided=False,
    ), request.user, "recorded_by")
    commission_paid = paid_commissions.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    expense_movements = scope_to_manager(CashMovement.objects.filter(
        business=business,
        movement_type=CashMovement.Type.EXPENSE,
        occurred_at__date__gte=start_date,
        occurred_at__date__lt=end_exclusive,
        is_voided=False,
    ), request.user, "recorded_by")
    expenses_total = expense_movements.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    for movement in expense_movements.values("occurred_at", "amount"):
        expense_day = timezone.localtime(movement["occurred_at"]).date()
        daily_totals[expense_day]["expenses"] += movement["amount"]

    chart_values = []
    for day in period_days:
        totals = daily_totals[day]
        chart_values.append({
            "day": day,
            "label": day.strftime("%d/%m"),
            "receipts": totals["receipts"],
            "expenses": totals["expenses"],
            "profit": totals["receipts"] - totals["commissions"] - totals["expenses"],
        })
    chart_values_numeric = [value for point in chart_values for value in (point["expenses"], point["profit"])] + [Decimal("0.00")]
    chart_min = min(chart_values_numeric)
    chart_max = max(chart_values_numeric)
    chart_span = chart_max - chart_min
    if chart_span == 0:
        chart_span = Decimal("1.00")
        chart_min -= Decimal("0.50")
        chart_max += Decimal("0.50")
    else:
        chart_padding = chart_span * Decimal("0.08")
        chart_min -= chart_padding
        chart_max += chart_padding
    chart_geometry = {"left": 68, "right": 890, "top": 18, "bottom": 238}
    chart_width = chart_geometry["right"] - chart_geometry["left"]
    chart_height = chart_geometry["bottom"] - chart_geometry["top"]
    point_total = max(len(chart_values) - 1, 1)
    for index, point in enumerate(chart_values):
        x = chart_geometry["left"] + (chart_width / 2 if len(chart_values) == 1 else chart_width * index / point_total)
        point["x"] = round(x, 1)
        point["expense_y"] = round(chart_geometry["top"] + float((chart_max - point["expenses"]) / (chart_max - chart_min)) * chart_height, 1)
        point["profit_y"] = round(chart_geometry["top"] + float((chart_max - point["profit"]) / (chart_max - chart_min)) * chart_height, 1)
    expense_path = " ".join(("M" if index == 0 else "L") + f"{point['x']},{point['expense_y']}" for index, point in enumerate(chart_values))
    profit_path = " ".join(("M" if index == 0 else "L") + f"{point['x']},{point['profit_y']}" for index, point in enumerate(chart_values))
    chart_y_ticks = []
    for index in range(5):
        tick_value = chart_max - (chart_max - chart_min) * Decimal(index) / Decimal("4")
        tick_y = chart_geometry["top"] + chart_height * index / 4
        chart_y_ticks.append({"value": tick_value, "y": round(tick_y, 1)})
    if len(chart_values) <= 7:
        x_tick_indices = list(range(len(chart_values)))
    else:
        x_tick_indices = sorted({round(index * (len(chart_values) - 1) / 6) for index in range(7)})
    chart_x_ticks = [{"x": chart_values[index]["x"], "label": chart_values[index]["label"]} for index in x_tick_indices]

    payment_methods = list(
        customer_receipts.values("payment_method")
        .annotate(count=Count("pk"), total=Sum("amount"))
        .order_by("payment_method")
    )
    payment_method_labels = dict(CashMovement.PaymentMethod.choices)
    for row in payment_methods:
        row["payment_method_label"] = payment_method_labels.get(row["payment_method"], row["payment_method"])

    establishment = business
    report = {
        "form": form,
        "start_date": start_date,
        "end_date": end_date,
        "period_label": period_label,
        "wash_count": wash_count,
        "service_revenue": service_revenue,
        "customer_receipts": receipts_total,
        "commission_earned": commission_earned,
        "commission_paid": commission_paid,
        "expenses_total": expenses_total,
        "estimated_profit": receipts_total - commission_earned - expenses_total,
        "chart_values": chart_values,
        "chart_y_ticks": chart_y_ticks,
        "chart_x_ticks": chart_x_ticks,
        "chart_zero_y": round(chart_geometry["top"] + float(chart_max / (chart_max - chart_min)) * chart_height, 1),
        "chart_expense_path": expense_path,
        "chart_profit_path": profit_path,
        "services": services,
        "washers": washers,
        "payment_methods": payment_methods,
        "currency_code": establishment.currency_code if establishment else "",
        "auto_print": request.GET.get("export") == "print",
    }
    if request.GET.get("export") == "pdf" and form.is_valid():
        return _reports_pdf(report)
    return render(request, "rapports/report_dashboard.html", report)
