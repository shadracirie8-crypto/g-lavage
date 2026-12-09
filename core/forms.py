from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import BusinessProfile

User = get_user_model()


class LoginForm(forms.Form):
    email = forms.CharField(label="Adresse e-mail", widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "username", "placeholder": "E-mail ou nom d’utilisateur", "autofocus": True}))
    password = forms.CharField(label="Mot de passe", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "current-password", "placeholder": "Mot de passe"}))


class OwnerRegistrationForm(forms.Form):
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off", "aria-hidden": "true"}))
    first_name = forms.CharField(label="Prénom(s) du propriétaire", max_length=150, widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "given-name"}))
    last_name = forms.CharField(label="Nom du propriétaire", max_length=150, widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "family-name"}))
    owner_phone = forms.CharField(label="Téléphone du propriétaire", max_length=40, widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "tel"}))
    business_name = forms.CharField(label="Nom de l’établissement", max_length=150, widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "organization"}))
    email = forms.EmailField(label="E-mail de l’établissement et de connexion", widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}))
    logo = forms.ImageField(
        label="Logo",
        required=False,
        widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*"}),
    )
    address = forms.CharField(label="Adresse", required=False, widget=forms.Textarea(attrs={"class": "form-control", "rows": 3, "autocomplete": "street-address"}))
    business_phone = forms.CharField(label="Téléphone de l’établissement", max_length=40, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    currency_code = forms.CharField(label="Code devise", max_length=3, required=False, initial="XOF", widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "XOF"}))
    receipt_footer = forms.CharField(label="Pied de reçu", max_length=200, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))

    MAX_LOGO_SIZE = 2 * 1024 * 1024
    MAX_LOGO_PIXELS = 16_000_000

    def clean_website(self):
        value = self.cleaned_data.get("website", "")
        if value:
            raise ValidationError("Le formulaire n’a pas pu être validé.")
        return value

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        if logo:
            if logo.size > self.MAX_LOGO_SIZE:
                raise ValidationError("Le logo ne doit pas dépasser 2 Mio.")
            image = getattr(logo, "image", None)
            if image and image.width * image.height > self.MAX_LOGO_PIXELS:
                raise ValidationError("La résolution du logo est trop élevée (maximum 16 mégapixels).")
        return logo

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if len(email) > User._meta.get_field("username").max_length:
            raise ValidationError("L’adresse e-mail est trop longue pour être utilisée comme identifiant.")
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise ValidationError("Cette adresse e-mail est déjà associée à un compte.")
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Les deux mots de passe ne correspondent pas.")
        elif password1:
            candidate = User(username=cleaned.get("email", ""), email=cleaned.get("email", ""), first_name=cleaned.get("first_name", ""), last_name=cleaned.get("last_name", ""))
            try:
                validate_password(password1, candidate)
            except ValidationError as error:
                self.add_error("password1", error)
        return cleaned


class ManagerCreationForm(forms.Form):
    first_name = forms.CharField(label="Prénom(s)", max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(label="Nom", max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(label="Adresse e-mail de connexion", widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}))
    phone = forms.CharField(label="Téléphone", max_length=40, widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "tel"}))
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if len(email) > User._meta.get_field("username").max_length:
            raise ValidationError("L’adresse e-mail est trop longue pour être utilisée comme identifiant.")
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise ValidationError("Cette adresse e-mail est déjà associée à un compte.")
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Les deux mots de passe ne correspondent pas.")
        elif password1:
            candidate = User(username=cleaned.get("email", ""), email=cleaned.get("email", ""), first_name=cleaned.get("first_name", ""), last_name=cleaned.get("last_name", ""))
            try:
                validate_password(password1, candidate)
            except ValidationError as error:
                self.add_error("password1", error)
        return cleaned


class SubscriptionPaymentDeclarationForm(forms.Form):
    transaction_reference = forms.CharField(
        label="Référence de transaction Wave",
        max_length=120,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "placeholder": "Référence affichée dans Wave"}),
    )


class SupportTicketForm(forms.Form):
    category = forms.ChoiceField(label="Type de demande", choices=(
        ("question", "Question"), ("complaint", "Réclamation"),
        ("suggestion", "Suggestion"), ("other", "Autre demande"),
    ), widget=forms.Select(attrs={"class": "form-control"}))
    subject = forms.CharField(label="Objet", max_length=160, widget=forms.TextInput(attrs={"class": "form-control"}))
    body = forms.CharField(label="Message", max_length=5000, widget=forms.Textarea(attrs={"class": "form-control", "rows": 5}))


class SupportMessageForm(forms.Form):
    body = forms.CharField(label="Réponse", max_length=5000, widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}))
