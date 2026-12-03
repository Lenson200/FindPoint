from django.contrib import admin

from .models import Category, CustomerPrice, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "updated_at")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "sku", "name", "category", "base_price", "is_wholesale", "is_active", "updated_at"
    )
    list_filter = ("category", "is_wholesale", "is_active")
    search_fields = ("sku", "name")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(CustomerPrice)
class CustomerPriceAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "price", "minimum_quantity", "is_active", "updated_at")
    list_filter = ("is_active", "product")
    search_fields = ("user__username", "user__email", "product__sku", "product__name")

