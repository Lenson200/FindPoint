from django.contrib import admin

from .models import ConsultationAppointment, EventBooking


@admin.register(EventBooking)
class EventBookingAdmin(admin.ModelAdmin):
    list_display = ("reference", "event_name", "event_date", "name", "status", "updated_at")
    list_filter = ("status", "event_date")
    search_fields = ("reference", "event_name", "name", "email")


@admin.register(ConsultationAppointment)
class ConsultationAppointmentAdmin(admin.ModelAdmin):
    list_display = ("reference", "topic", "starts_at", "name", "status", "updated_at")
    list_filter = ("status", "starts_at")
    search_fields = ("reference", "topic", "name", "email")

