from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

phone_validator = RegexValidator(r"^\+?[0-9 ()-]{7,20}$", "Enter a valid telephone number.")


class ContactMixin(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, validators=[phone_validator], blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class EventBooking(ContactMixin):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.CharField(max_length=24, unique=True, editable=False)
    event_name = models.CharField(max_length=180)
    event_date = models.DateField()
    location = models.CharField(max_length=240)
    guest_count = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    event_type = models.CharField(max_length=80)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)

    class Meta:
        ordering = ("event_date",)

    def clean(self):
        if self.event_date and self.event_date < timezone.localdate():
            raise ValidationError({"event_date": "Event date cannot be in the past."})

    def save(self, *args, **kwargs):
        if not self.reference:
            from uuid import uuid4

            self.reference = f"EVT-{uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)


class ConsultationAppointment(ContactMixin):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.CharField(max_length=24, unique=True, editable=False)
    starts_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(default=30)
    topic = models.CharField(max_length=180)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)

    class Meta:
        ordering = ("starts_at",)

    def clean(self):
        if self.duration_minutes not in (15, 30, 45, 60, 90, 120):
            raise ValidationError({"duration_minutes": "Choose a supported consultation duration."})
        if self.starts_at and self.starts_at <= timezone.now():
            raise ValidationError({"starts_at": "Appointment must be in the future."})

    def save(self, *args, **kwargs):
        if not self.reference:
            from uuid import uuid4

            self.reference = f"CON-{uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

