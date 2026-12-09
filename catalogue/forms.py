from django import forms

from .models import Service


class ServiceForm(forms.ModelForm):
    def __init__(self, *args, business, **kwargs):
        super().__init__(*args, **kwargs)
        self.business = business
        self.fields["category"].queryset = self.fields["category"].queryset.filter(business=business)

    class Meta:
        model = Service
        fields = ("name", "category", "description", "price", "is_active")
        labels = {
            "name": "Nom du service",
            "category": "Catégorie",
            "description": "Description",
            "price": "Prix",
            "is_active": "Service actif",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "price": forms.NumberInput(attrs={"class": "form-control", "min": "0", "step": "0.01"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-checkbox"}),
        }
