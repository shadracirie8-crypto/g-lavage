from django.db import models
from django.conf import settings


class Employee(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="employees", verbose_name="établissement", null=True, blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="employee_record",
        verbose_name="compte de connexion",
        null=True,
        blank=True,
    )
    class Role(models.TextChoices):
        MANAGER = "manager", "Gérant"
        CASHIER = "cashier", "Caissier"
        WASHER = "washer", "Laveur"
        OTHER = "other", "Autre"

    full_name = models.CharField("nom complet", max_length=150)
    phone = models.CharField("téléphone", max_length=40, blank=True)
    role = models.CharField("fonction", max_length=20, choices=Role.choices, default=Role.WASHER)
    is_active = models.BooleanField("actif", default=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        verbose_name = "employé"
        verbose_name_plural = "employés"

    def __str__(self):
        return self.full_name
