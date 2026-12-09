from django import forms
from django.core.exceptions import ValidationError

MAX_CUSTOM_PERIOD_DAYS = 366


class ReportPeriodForm(forms.Form):
    PERIOD_CHOICES = (
        ("today", "Aujourd’hui"),
        ("this_month", "Ce mois-ci"),
        ("last_month", "Mois passé"),
        ("custom", "Période personnalisée"),
    )

    period = forms.ChoiceField(
        label="Période",
        choices=PERIOD_CHOICES,
        widget=forms.Select(attrs={"class": "date-filter-select"}),
    )
    start_date = forms.DateField(
        label="Du",
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    end_date = forms.DateField(
        label="Au",
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("period") == "custom":
            start_date = cleaned_data.get("start_date")
            end_date = cleaned_data.get("end_date")
            if not start_date or not end_date:
                raise ValidationError("Sélectionne les dates de début et de fin.")
            if start_date > end_date:
                raise ValidationError("La date de début doit précéder ou égaler la date de fin.")
            if (end_date - start_date).days + 1 > MAX_CUSTOM_PERIOD_DAYS:
                raise ValidationError("La période personnalisée ne peut pas dépasser 366 jours.")
        return cleaned_data
