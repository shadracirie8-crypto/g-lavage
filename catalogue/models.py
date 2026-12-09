from django.core.validators import MinValueValidator
from django.db import models


class ServiceCategory(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="service_categories", verbose_name="établissement", null=True, blank=True)
    name = models.CharField("nom", max_length=100)
    is_active = models.BooleanField("active", default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=("business", "name"), name="unique_category_per_business")]
        verbose_name = "catégorie de service"
        verbose_name_plural = "catégories de services"

    def __str__(self):
        return self.name


class Service(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="services", verbose_name="établissement", null=True, blank=True)
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        related_name="services",
        verbose_name="catégorie",
        null=True,
        blank=True,
    )
    name = models.CharField("nom du service", max_length=150)
    description = models.TextField("description", blank=True)
    price = models.DecimalField(
        "prix",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    is_active = models.BooleanField("actif", default=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("mis à jour le", auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "service"
        verbose_name_plural = "services"

    def __str__(self):
        return self.name
