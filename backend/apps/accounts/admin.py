from django.contrib import admin

from .models import CustomerProfile


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user", "company", "account_type", "approval_status",
        "is_approved_wholesale", "reviewed_by", "reviewed_at", "created_at",
    )
    list_filter = ("account_type", "approval_status", "is_approved_wholesale")
    search_fields = ("user__username", "user__email", "company")
    readonly_fields = ("reviewed_by", "reviewed_at", "created_at", "updated_at")

