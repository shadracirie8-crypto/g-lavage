import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Wash(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="washes", verbose_name="établissement", null=True, blank=True)
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "En cours"
        COMPLETED = "completed", "Terminé"
        WAITING = "waiting", "En attente"
        CANCELLED = "cancelled", "Annulé"

    reference = models.UUIDField("référence reçu / lavage", default=uuid.uuid4, unique=True, editable=False)
    tracking_token = models.UUIDField(
        "jeton privé de suivi client",
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="washes_created",
        verbose_name="enregistré par",
        null=True,
        blank=True,
    )
    status = models.CharField("état", max_length=20, choices=Status.choices, default=Status.WAITING)
    cancellation_reason = models.TextField("motif d’annulation", blank=True)
    cancelled_at = models.DateTimeField("annulé le", null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="washes_cancelled",
        verbose_name="annulé par",
        null=True,
        blank=True,
    )
    customer = models.ForeignKey(
        "clients.Customer",
        on_delete=models.SET_NULL,
        related_name="washes",
        verbose_name="client",
        null=True,
        blank=True,
    )
    vehicle = models.ForeignKey(
        "clients.Vehicle",
        on_delete=models.SET_NULL,
        related_name="washes",
        verbose_name="véhicule",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField("date et heure", auto_now_add=True)
    note = models.TextField("note", blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "lavage"
        verbose_name_plural = "lavages"

    def __str__(self):
        return f"Lavage #{self.pk or 'nouveau'} — {self.reference}"

    @property
    def service_total(self):
        return sum((line.line_total for line in self.lines.all()), start=0)

    @property
    def commission_total(self):
        return sum(
            (line.commission_amount for line in self.lines.filter(commission_is_voided=False)),
            start=0,
        )

    @property
    def establishment_net(self):
        return self.service_total - self.commission_total


class WashLine(models.Model):
    wash = models.ForeignKey(Wash, on_delete=models.CASCADE, related_name="lines", verbose_name="lavage")
    service = models.ForeignKey(
        "catalogue.Service",
        on_delete=models.PROTECT,
        related_name="wash_lines",
        verbose_name="service",
    )
    service_name = models.CharField("nom du service au moment de la vente", max_length=150)
    unit_price = models.DecimalField(
        "prix unitaire au moment de la vente",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    quantity = models.PositiveIntegerField("quantité", default=1, validators=[MinValueValidator(1)])
    washer = models.ForeignKey(
        "personnel.Employee",
        on_delete=models.PROTECT,
        related_name="wash_lines",
        verbose_name="laveur attribué",
    )
    commission_amount = models.DecimalField(
        "commission du laveur",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    commission_is_voided = models.BooleanField("commission annulée", default=False)
    commission_void_reason = models.TextField("motif d’annulation de commission", blank=True)
    commission_voided_at = models.DateTimeField("commission annulée le", null=True, blank=True)
    commission_voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="wash_commissions_voided",
        verbose_name="commission annulée par",
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "prestation du lavage"
        verbose_name_plural = "prestations du lavage"

    def __str__(self):
        return self.service_name

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    @property
    def establishment_net(self):
        commission = 0 if self.commission_is_voided else self.commission_amount
        return self.line_total - commission
