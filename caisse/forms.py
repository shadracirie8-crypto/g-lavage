from decimal import Decimal
from datetime import datetime

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Sum

from core.money import format_money
from core.permissions import scope_to_manager
from lavages.models import Wash, WashLine
from personnel.models import Employee

from .models import CashMovement


class CashClosingForm(forms.Form):
    month = forms.CharField(
        label="Mois à clôturer",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "month"}),
    )

    def clean_month(self):
        value = self.cleaned_data["month"]
        try:
            return datetime.strptime(value, "%Y-%m").date().replace(day=1)
        except ValueError as exc:
            raise ValidationError("Sélectionne un mois valide.") from exc


class ExpenseForm(forms.Form):
    expense_category = forms.CharField(
        label="Catégorie de dépense",
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Ex. eau, électricité, entretien"}),
    )
    description = forms.CharField(
        label="Motif / description",
        max_length=250,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Détail de la dépense"}),
    )
    amount = forms.DecimalField(
        label="Montant",
        min_value=Decimal("0.01"),
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": "0.01", "step": "0.01"}),
    )
    payment_method = forms.ChoiceField(
        label="Moyen de paiement",
        choices=CashMovement.PaymentMethod.choices,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def clean_expense_category(self):
        return self.cleaned_data["expense_category"].strip()

    def clean_description(self):
        return self.cleaned_data["description"].strip()


class CommissionPaymentForm(forms.Form):
    employee = forms.ModelChoiceField(
        label="Laveur",
        queryset=Employee.objects.none(),
        empty_label="Sélectionner un laveur",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    amount = forms.DecimalField(
        label="Montant versé",
        min_value=Decimal("0.01"),
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": "0.01", "step": "0.01"}),
    )
    payment_method = forms.ChoiceField(
        label="Moyen de paiement",
        choices=CashMovement.PaymentMethod.choices,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    description = forms.CharField(
        label="Note (facultative)",
        required=False,
        max_length=250,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, business, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.business = business
        self.user = user
        employees = Employee.objects.filter(business=business, role=Employee.Role.WASHER)
        if user is not None and user.groups.filter(name="Gérant").exists() and not user.is_superuser and not user.groups.filter(name="Administrateur").exists():
            employees = employees.filter(wash_lines__wash__created_by=user)
        self.fields["employee"].queryset = employees.distinct().order_by("full_name")

    def clean(self):
        cleaned_data = super().clean()
        employee = cleaned_data.get("employee")
        amount = cleaned_data.get("amount")
        if employee and amount is not None:
            earned = scope_to_manager(WashLine.objects.filter(
                wash__business=self.business,
                washer=employee,
                commission_is_voided=False,
            ), self.user, "wash__created_by").exclude(wash__status=Wash.Status.CANCELLED).aggregate(total=Sum("commission_amount"))["total"] or Decimal("0.00")
            paid = scope_to_manager(CashMovement.objects.filter(
                business=self.business,
                employee=employee,
                movement_type=CashMovement.Type.COMMISSION_PAYMENT,
                is_voided=False,
            ), self.user, "recorded_by").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
            due = earned - paid
            if due <= 0:
                self.add_error("amount", "Ce laveur n’a pas de commission à régler.")
            elif amount > due:
                self.add_error("amount", f"Le solde dû est de {format_money(due)} au maximum.")
        return cleaned_data


class CancellationReasonForm(forms.Form):
    reason = forms.CharField(
        label="Motif de l’annulation",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
    )
