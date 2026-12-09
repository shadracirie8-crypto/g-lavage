from decimal import Decimal

from django import forms
from django.db import transaction

from catalogue.models import Service
from caisse.models import CashMovement
from clients.models import Customer, Vehicle
from personnel.models import Employee

from .models import Wash, WashLine


class WashRegistrationForm(forms.Form):
    last_name = forms.CharField(label="Nom du client", max_length=75)
    first_name = forms.CharField(label="Prénom du client", max_length=75)
    phone = forms.CharField(label="Numéro de téléphone", max_length=40)
    registration = forms.CharField(label="Matricule du véhicule", max_length=30)
    vehicle_description = forms.CharField(label="Marque / modèle", max_length=80)
    service = forms.ModelChoiceField(
        label="Service",
        queryset=Service.objects.none(),
        empty_label="Sélectionner un service",
    )
    washer = forms.ModelChoiceField(
        label="Laveur attribué",
        queryset=Employee.objects.none(),
        empty_label="Sélectionner un laveur",
    )
    commission_amount = forms.DecimalField(
        label="Commission du laveur",
        min_value=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        help_text="Ce montant est réservé au laveur et déduit en interne du prix du service.",
    )

    def __init__(self, *args, business, **kwargs):
        super().__init__(*args, **kwargs)
        self.business = business
        self.fields["service"].queryset = Service.objects.filter(business=business, is_active=True).order_by("name")
        self.fields["washer"].queryset = Employee.objects.filter(
            business=business,
            role=Employee.Role.WASHER,
            is_active=True,
        ).order_by("full_name")
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean(self):
        cleaned_data = super().clean()
        first_name = cleaned_data.get("first_name", "").strip()
        last_name = cleaned_data.get("last_name", "").strip()
        if len(f"{first_name} {last_name}") > 150:
            self.add_error("last_name", "Le nom complet ne peut pas dépasser 150 caractères.")
        service = cleaned_data.get("service")
        commission = cleaned_data.get("commission_amount")
        if service and commission is not None and commission > service.price:
            self.add_error("commission_amount", "La commission ne peut pas dépasser le prix du service.")
        return cleaned_data

    @transaction.atomic
    def save(self, user):
        data = self.cleaned_data
        customer = Customer.objects.create(
            business=self.business,
            full_name=f"{data['first_name'].strip()} {data['last_name'].strip()}",
            phone=data["phone"].strip(),
        )
        vehicle = Vehicle.objects.create(
            business=self.business,
            customer=customer,
            registration=data["registration"].strip(),
            make=data["vehicle_description"].strip(),
        )
        wash = Wash.objects.create(business=self.business, created_by=user, customer=customer, vehicle=vehicle)
        service = data["service"]
        WashLine.objects.create(
            wash=wash,
            service=service,
            service_name=service.name,
            unit_price=service.price,
            quantity=1,
            washer=data["washer"],
            commission_amount=data["commission_amount"],
        )
        return wash


class WashCancellationForm(forms.Form):
    reason = forms.CharField(
        label="Motif de l’annulation",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
    )


class WashPaymentForm(forms.Form):
    payment_method = forms.ChoiceField(
        label="Moyen de paiement",
        choices=CashMovement.PaymentMethod.choices,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
