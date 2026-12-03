from django.contrib import admin

from .models import Enquiry, QuotationRequest, SupplierRegistration


class QuotationInline(admin.StackedInline):
    model = QuotationRequest
    extra = 0


class SupplierInline(admin.StackedInline):
    model = SupplierRegistration
    extra = 0


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = (
        "reference", "subject", "name", "kind", "department", "assigned_to",
        "status", "updated_at",
    )
    list_filter = ("kind", "department", "status", "assigned_to", "routed_to")
    search_fields = ("reference", "name", "email", "subject")
    readonly_fields = ("reference", "created_at", "updated_at")
    inlines = (QuotationInline, SupplierInline)

