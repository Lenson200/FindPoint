from django.contrib import admin

from .models import Order, OrderItem, TrackingEvent


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class TrackingEventInline(admin.TabularInline):
    model = TrackingEvent
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("reference", "customer", "status", "currency", "placed_at")
    list_filter = ("status", "currency")
    search_fields = ("reference", "customer__username", "customer__email", "tracking_reference")
    inlines = (OrderItemInline, TrackingEventInline)

