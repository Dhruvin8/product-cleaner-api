import re
from django.utils import timezone
from rest_framework import serializers
from .cleaning import VALID_CATEGORIES, SKU_PATTERN
from .models import Product


class ProductSerializer(serializers.ModelSerializer):
    updated_at = serializers.DateField(required=False, default=timezone.localdate)

    class Meta:
        model = Product
        fields = ["sku", "name", "category", "price_paise", "stock", "updated_at"]

    def validate_sku(self, value):
        value = value.strip().upper()
        if not SKU_PATTERN.fullmatch(value):
            raise serializers.ValidationError("SKU must match the format ABC-123.")
        queryset = Product.objects.filter(sku=value)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("A product with this SKU already exists.")
        return value

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Name must not be empty.")
        return value

    def validate_category(self, value):
        value = value.strip().lower()
        if value not in VALID_CATEGORIES:
            raise serializers.ValidationError(
                "Category must be lighting, seating, or storage."
            )
        return value

    def validate_price_paise(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Stock must be zero or greater.")
        return value
