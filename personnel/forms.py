from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.utils.crypto import get_random_string

from .models import Employee


class EmployeeForm(forms.ModelForm):
    manager_email = forms.EmailField(
        label="Adresse e-mail de connexion",
        required=False,
        widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
    )
    temporary_password = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Employee
        fields = ("full_name", "phone", "role", "is_active")
        labels = {
            "full_name": "Nom et prénom",
            "phone": "Numéro de téléphone",
            "role": "Fonction",
            "is_active": "Personnel actif",
        }
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "name"}),
            "phone": forms.TextInput(attrs={"class": "form-control", "autocomplete": "tel"}),
            "role": forms.Select(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-checkbox"}),
        }

    def __init__(self, *args, business, **kwargs):
        super().__init__(*args, **kwargs)
        self.business = business
        self.reusable_manager_user = None
        self.fields["temporary_password"].initial = get_random_string(14)
        if self.instance and self.instance.user_id:
            self.fields["manager_email"].initial = self.instance.user.email
            self.fields["temporary_password"].initial = ""

    def clean_full_name(self):
        return self.cleaned_data["full_name"].strip()

    def clean_phone(self):
        return self.cleaned_data["phone"].strip()

    def clean_manager_email(self):
        email = (self.cleaned_data.get("manager_email") or "").strip().lower()
        User = get_user_model()
        if email and len(email) > User._meta.get_field("username").max_length:
            raise ValidationError("L’adresse e-mail est trop longue pour être utilisée comme identifiant.")
        return email

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("manager_email")
        if cleaned.get("role") == Employee.Role.MANAGER:
            if not email:
                self.add_error("manager_email", "L’adresse e-mail est obligatoire pour créer un compte gérant.")
            else:
                User = get_user_model()
                matches = User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).distinct()
                if self.instance and self.instance.user_id:
                    matches = matches.exclude(pk=self.instance.user_id)
                if matches.exists():
                    candidate = matches.first() if matches.count() == 1 else None
                    reusable = bool(
                        candidate
                        and not candidate.is_active
                        and not Employee.objects.filter(user=candidate).exists()
                        and candidate.groups.filter(name="Gérant").exists()
                        and self._belongs_to_this_business(candidate)
                    )
                    if reusable:
                        self.reusable_manager_user = candidate
                    else:
                        self.add_error("manager_email", "Cette adresse e-mail est déjà utilisée par un compte actif ou rattaché à un autre établissement.")
        if self.instance and self.instance.user_id and cleaned.get("role") != Employee.Role.MANAGER:
            self.add_error("role", "La fonction d’un gérant disposant d’un compte ne peut pas être modifiée ici.")
        if cleaned.get("role") == Employee.Role.MANAGER and not (self.instance and self.instance.user_id):
            if not cleaned.get("temporary_password"):
                self.add_error(None, "Le mot de passe provisoire n’a pas été généré. Recharge le formulaire.")
        return cleaned

    def _belongs_to_this_business(self, user):
        from core.models import AccountProfile

        return AccountProfile.objects.filter(user=user, business=self.business).exists()
