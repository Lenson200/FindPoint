from django.contrib.auth import get_user_model
from django.core.validators import RegexValidator
from django.db import models

User = get_user_model()
phone_validator = RegexValidator(r"^\+?[0-9 ()-]{7,20}$", "Enter a valid telephone number.")


class CustomerProfile(models.Model):
    class ApprovalStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class AccountType(models.TextChoices):
        RETAIL = "retail", "Retail"
        BUSINESS = "business", "Business"
        WHOLESALE = "wholesale", "Wholesale"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="customer_profile")
    account_type = models.CharField(max_length=20, choices=AccountType.choices, default=AccountType.RETAIL)
    company = models.CharField(max_length=180, blank=True)
    phone = models.CharField(max_length=20, validators=[phone_validator], blank=True)
    address = models.TextField(blank=True)
    is_approved_wholesale = models.BooleanField(default=False)
    approval_status = models.CharField(
        max_length=12, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING
    )
    rejection_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_customers"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.company or self.user.get_full_name() or self.user.username

