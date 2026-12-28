from django.core.validators import FileExtensionValidator, RegexValidator
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

phone_validator = RegexValidator(r"^\+?[0-9 ()-]{7,20}$", "Enter a valid telephone number.")


class Enquiry(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        ROUTED = "routed", "Routed"
        IN_PROGRESS = "in_progress", "In progress"
        CLOSED = "closed", "Closed"

    class Kind(models.TextChoices):
        GENERAL = "general", "General"
        SALES = "sales", "Sales"
        SUPPORT = "support", "Support"
        WHOLESALE = "wholesale", "Wholesale"

    reference = models.CharField(max_length=24, unique=True, editable=False)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, validators=[phone_validator], blank=True)
    subject = models.CharField(max_length=180)
    message = models.TextField()
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.GENERAL)
    routed_to = models.EmailField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    department = models.CharField(max_length=50, blank=True)
    assigned_to = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_enquiries"
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.reference}: {self.subject}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from uuid import uuid4

            self.reference = f"ENQ-{uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)


class QuotationRequest(models.Model):
    enquiry = models.OneToOneField(Enquiry, on_delete=models.CASCADE, related_name="quotation")
    company = models.CharField(max_length=180, blank=True)
    product_interest = models.TextField()
    quantity = models.PositiveIntegerField(default=1)
    budget = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    needed_by = models.DateField(null=True, blank=True)


class SupplierRegistration(models.Model):
    enquiry = models.OneToOneField(Enquiry, on_delete=models.CASCADE, related_name="supplier_registration")
    company_name = models.CharField(max_length=180)
    registration_number = models.CharField(max_length=80)
    product_categories = models.TextField()
    website = models.URLField(blank=True)
    address = models.TextField()
    contact_job_title = models.CharField(max_length=120, blank=True)
    country_of_supply = models.CharField(max_length=100, blank=True)
    tax_number = models.CharField(max_length=80, blank=True)
    years_in_business = models.PositiveSmallIntegerField(default=0)
    minimum_order_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    lead_time_days = models.PositiveSmallIntegerField(default=1)
    monthly_capacity = models.CharField(max_length=180, blank=True)
    certifications = models.TextField(blank=True)
    quality_assurance = models.TextField(blank=True)
    payment_terms = models.CharField(max_length=180, blank=True)
    requirements_accepted = models.BooleanField(default=False)
    document = models.FileField(
        upload_to="supplier-documents/%Y/%m/",
        blank=True,
        validators=[FileExtensionValidator(["pdf", "doc", "docx"])],
    )

