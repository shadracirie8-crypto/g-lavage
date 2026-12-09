from django.db import models


class Customer(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="customers", verbose_name="établissement", null=True, blank=True)
    full_name = models.CharField("nom du client", max_length=150)
    phone = models.CharField("téléphone", max_length=40, blank=True)
    notes = models.TextField("notes", blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        verbose_name = "client"
        verbose_name_plural = "clients"

    def __str__(self):
        return self.full_name


class Vehicle(models.Model):
    business = models.ForeignKey("core.BusinessProfile", on_delete=models.CASCADE, related_name="vehicles", verbose_name="établissement", null=True, blank=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        related_name="vehicles",
        verbose_name="client",
        null=True,
        blank=True,
    )
    registration = models.CharField("immatriculation", max_length=30, blank=True, db_index=True)
    make = models.CharField("marque", max_length=80, blank=True)
    model = models.CharField("modèle", max_length=80, blank=True)
    color = models.CharField("couleur", max_length=50, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        ordering = ["registration", "make", "model"]
        verbose_name = "véhicule"
        verbose_name_plural = "véhicules"

    def __str__(self):
        details = " ".join(part for part in [self.make, self.model] if part)
        return self.registration or details or f"Véhicule #{self.pk or 'nouveau'}"
