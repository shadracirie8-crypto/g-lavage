from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class CashMovement(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="cash_movements", verbose_name="établissement", null=True, blank=True)
    class Type(models.TextChoices):
        WASH_PAYMENT = "wash_payment", "Encaissement d’un lavage"
        EXPENSE = "expense", "Dépense"
        COMMISSION_PAYMENT = "commission_payment", "Paiement d’une commission"
        OTHER_INCOME = "other_income", "Autre entrée"
        OTHER_EXPENSE = "other_expense", "Autre sortie"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Espèces"
        TRANSFER = "transfer", "Virement / transfert"
        CARD = "card", "Carte"
        OTHER = "other", "Autre"

    movement_type = models.CharField("type de mouvement", max_length=30, choices=Type.choices)
    amount = models.DecimalField(
        "montant",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    payment_method = models.CharField(
        "moyen de paiement", max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.CASH
    )
    occurred_at = models.DateTimeField("date et heure", auto_now_add=True)
    description = models.CharField("motif / description", max_length=250, blank=True)
    expense_category = models.CharField("catégorie de dépense", max_length=100, blank=True)
    wash = models.ForeignKey(
        "lavages.Wash",
        on_delete=models.PROTECT,
        related_name="cash_movements",
        verbose_name="lavage lié",
        null=True,
        blank=True,
    )
    employee = models.ForeignKey(
        "personnel.Employee",
        on_delete=models.PROTECT,
        related_name="commission_payments",
        verbose_name="laveur payé",
        null=True,
        blank=True,
    )
    is_voided = models.BooleanField("mouvement annulé", default=False)
    void_reason = models.TextField("motif d’annulation", blank=True)
    voided_at = models.DateTimeField("annulé le", null=True, blank=True)
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="cash_movements_voided",
        verbose_name="annulé par",
        null=True,
        blank=True,
    )
    reversal_of = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        related_name="reversal",
        verbose_name="mouvement annulé",
        null=True,
        blank=True,
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="cash_movements_recorded",
        verbose_name="enregistré par",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-occurred_at"]
        verbose_name = "mouvement de caisse"
        verbose_name_plural = "mouvements de caisse"

    def __str__(self):
        return f"{self.get_movement_type_display()} — {self.amount}"


class CashClosing(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="cash_closings", verbose_name="établissement", null=True, blank=True)
    period_start = models.DateField("début du mois")
    period_end = models.DateField("fin de période (exclue)")
    opening_balance = models.DecimalField("solde reporté", max_digits=12, decimal_places=2)
    total_incoming = models.DecimalField("total des entrées", max_digits=12, decimal_places=2)
    total_outgoing = models.DecimalField("total des sorties", max_digits=12, decimal_places=2)
    closing_balance = models.DecimalField("solde de clôture", max_digits=12, decimal_places=2)
    closed_at = models.DateTimeField("clôturé le", auto_now_add=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="cash_closings",
        verbose_name="clôturé par",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-period_start"]
        constraints = [models.UniqueConstraint(fields=("business", "period_start"), name="unique_cash_closing_per_business")]
        verbose_name = "clôture de caisse"
        verbose_name_plural = "clôtures de caisse"

    def __str__(self):
        return f"Clôture {self.period_start:%m/%Y} — {self.closing_balance}"
