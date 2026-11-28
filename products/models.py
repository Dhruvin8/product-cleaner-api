from django.db import models


class Product(models.Model):
    sku = models.CharField(max_length=7, unique=True)
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=20)
    price_paise = models.PositiveBigIntegerField()
    stock = models.PositiveIntegerField(default=0)
    updated_at = models.DateField()

    class Meta:
        ordering = ["sku"]

    def __str__(self):
        return f"{self.sku} - {self.name}"
