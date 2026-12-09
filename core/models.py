from datetime import timedelta

from django.db import models, transaction
from django.conf import settings
from django.utils import timezone


MONTHLY_SUBSCRIPTION_PRICE = 8000


def add_calendar_month(value):
    """Add one calendar month, clamping to that month's last day."""
    year = value.year + (value.month == 12)
    month = 1 if value.month == 12 else value.month + 1
    import calendar
    return value.replace(year=year, month=month, day=min(value.day, calendar.monthrange(year, month)[1]))


class BusinessProfile(models.Model):
    """Basic business details used by the application and printed receipts."""

    name = models.CharField("nom de l’établissement", max_length=150)
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_business",
        verbose_name="propriétaire",
        null=True,
        blank=True,
    )
    is_legacy = models.BooleanField("espace historique", default=False)
    logo = models.ImageField("logo", upload_to="establishment/logos/", blank=True, null=True)
    address = models.TextField("adresse", blank=True)
    phone = models.CharField("téléphone", max_length=40, blank=True)
    currency_code = models.CharField("code devise", max_length=3, blank=True)
    receipt_footer = models.CharField("pied de reçu", max_length=200, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("mis à jour le", auto_now=True)

    class Meta:
        verbose_name = "paramètre de l’établissement"
        verbose_name_plural = "paramètres de l’établissement"

    def __str__(self):
        return self.name


class BusinessSubscription(models.Model):
    class Status(models.TextChoices):
        TRIAL = "trial", "Essai gratuit"
        ACTIVE = "active", "Actif"
        GRACE = "grace", "Période de grâce"
        READ_ONLY = "read_only", "Lecture seule"

    business = models.OneToOneField(BusinessProfile, on_delete=models.CASCADE, related_name="subscription", verbose_name="établissement")
    trial_started_at = models.DateTimeField("début de l’essai")
    trial_ends_at = models.DateTimeField("fin de l’essai")
    paid_through = models.DateTimeField("abonnement payé jusqu’au", null=True, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("mis à jour le", auto_now=True)

    class Meta:
        verbose_name = "abonnement"
        verbose_name_plural = "abonnements"

    @property
    def status(self):
        now = timezone.now()
        if self.paid_through and now < self.paid_through:
            return self.Status.ACTIVE
        if now < self.trial_ends_at:
            return self.Status.TRIAL
        if self.paid_through:
            grace_ends_at = self.paid_through + timedelta(days=3)
            if now < grace_ends_at:
                return self.Status.GRACE
        if now < self.trial_ends_at + timedelta(days=3):
            return self.Status.GRACE
        return self.Status.READ_ONLY

    @property
    def is_read_only(self):
        return self.status == self.Status.READ_ONLY

    @property
    def access_ends_at(self):
        return self.paid_through or self.trial_ends_at

    def __str__(self):
        return f"Abonnement — {self.business.name}"


class SubscriptionPayment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "À vérifier"
        CONFIRMED = "confirmed", "Confirmé"
        REJECTED = "rejected", "Refusé"

    subscription = models.ForeignKey(BusinessSubscription, on_delete=models.PROTECT, related_name="payments", verbose_name="abonnement")
    amount = models.PositiveIntegerField("montant (FCFA)", default=MONTHLY_SUBSCRIPTION_PRICE)
    transaction_reference = models.CharField("référence de transaction Wave", max_length=120)
    status = models.CharField("état", max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField("déclaré le", auto_now_add=True)
    confirmed_at = models.DateTimeField("confirmé le", null=True, blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="confirmed_subscription_payments", verbose_name="confirmé par")

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "paiement d’abonnement"
        verbose_name_plural = "paiements d’abonnement"

    def confirm(self, user):
        with transaction.atomic():
            payment = SubscriptionPayment.objects.select_for_update().select_related("subscription").get(pk=self.pk)
            if payment.status != self.Status.PENDING:
                return False
            subscription = BusinessSubscription.objects.select_for_update().get(pk=payment.subscription_id)
            now = timezone.now()
            anchor = max(now, subscription.trial_ends_at, subscription.paid_through or now)
            subscription.paid_through = add_calendar_month(anchor)
            subscription.save(update_fields=("paid_through", "updated_at"))
            payment.status = self.Status.CONFIRMED
            payment.confirmed_at = now
            payment.confirmed_by = user
            payment.save(update_fields=("status", "confirmed_at", "confirmed_by"))
            return True

    def __str__(self):
        return f"{self.amount} FCFA — {self.subscription.business.name}"


class SupportTicket(models.Model):
    class Category(models.TextChoices):
        QUESTION = "question", "Question"
        COMPLAINT = "complaint", "Réclamation"
        SUGGESTION = "suggestion", "Suggestion"
        OTHER = "other", "Autre demande"

    class Status(models.TextChoices):
        OPEN = "open", "Ouvert"
        ANSWERED = "answered", "Réponse reçue"
        CLOSED = "closed", "Fermé"

    business = models.ForeignKey(BusinessProfile, on_delete=models.PROTECT, related_name="support_tickets", verbose_name="établissement")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="support_tickets", verbose_name="créé par")
    category = models.CharField("type de demande", max_length=12, choices=Category.choices, default=Category.QUESTION)
    subject = models.CharField("objet", max_length=160)
    status = models.CharField("état", max_length=12, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("mis à jour le", auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "demande au service client"
        verbose_name_plural = "demandes au service client"

    def __str__(self):
        return f"{self.subject} — {self.business.name}"


class SupportMessage(models.Model):
    class SenderType(models.TextChoices):
        CUSTOMER = "customer", "Établissement"
        OPERATOR = "operator", "Service client AutoLav"

    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages", verbose_name="demande")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="support_messages", verbose_name="expéditeur")
    sender_type = models.CharField("type d’expéditeur", max_length=10, choices=SenderType.choices)
    body = models.TextField("message")
    created_at = models.DateTimeField("envoyé le", auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")
        verbose_name = "message de support"
        verbose_name_plural = "messages de support"


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_events", verbose_name="compte")
    business = models.ForeignKey(BusinessProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_events", verbose_name="établissement")
    method = models.CharField("méthode", max_length=8)
    path = models.CharField("action / route", max_length=255)
    response_status = models.PositiveSmallIntegerField("résultat HTTP")
    occurred_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        ordering = ("-occurred_at",)
        verbose_name = "événement d’audit"
        verbose_name_plural = "journal d’audit"


class SecurityEvent(models.Model):
    class Kind(models.TextChoices):
        LOGIN_FAILED = "login_failed", "Connexion échouée"
        REGISTRATION_THROTTLED = "registration_throttled", "Inscription limitée"

    kind = models.CharField("type d’événement", max_length=32, choices=Kind.choices)
    address_digest = models.CharField("empreinte réseau", max_length=64)
    identifier_digest = models.CharField("empreinte identifiant", max_length=64, blank=True)
    occurred_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        ordering = ("-occurred_at",)
        indexes = [models.Index(fields=("kind", "occurred_at"), name="security_event_kind_time_idx")]
        verbose_name = "événement de sécurité"
        verbose_name_plural = "événements de sécurité"


class AccountProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="account_profile",
        verbose_name="compte",
    )
    phone = models.CharField("téléphone", max_length=40, blank=True)
    business = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="accounts",
        verbose_name="établissement",
        null=True,
        blank=True,
    )
    password_change_required = models.BooleanField("changement de mot de passe exigé", default=False)

    class Meta:
        verbose_name = "coordonnée de compte"
        verbose_name_plural = "coordonnées de comptes"

    def __str__(self):
        return self.user.get_full_name() or self.user.get_username()


class RegistrationThrottleBucket(models.Model):
    """Store short-lived, hashed-IP counters for public owner registration."""

    address_digest = models.CharField(max_length=64)
    bucket_start = models.DateTimeField()
    attempt_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("address_digest", "bucket_start"),
                name="unique_registration_ip_bucket",
            ),
        ]
        indexes = [models.Index(fields=("bucket_start",), name="registration_bucket_time_idx")]
