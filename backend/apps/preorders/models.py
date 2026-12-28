from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

User = get_user_model()


class ProduceProduct(models.Model):
    name = models.CharField(max_length=180, unique=True)
    sku = models.CharField(max_length=40, unique=True)
    image = models.CharField(max_length=240, blank=True)
    country_of_origin = models.CharField(max_length=100, blank=True)
    box_weight_kg = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    purchase_price_usd_per_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    selling_price_qar_per_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class ShipmentWeek(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        OPEN = "open", "Open for pre-orders"
        CLOSED = "closed", "Closed"
        CONSOLIDATED = "consolidated", "Consolidated"
        COMPLETED = "completed", "Completed"

    code = models.CharField(max_length=30, unique=True, blank=True)
    name = models.CharField(max_length=160, blank=True)
    origin_country = models.CharField(max_length=100)
    order_deadline = models.DateTimeField()
    departure_date = models.DateField()
    estimated_arrival_date = models.DateField()
    estimated_delivery_date = models.DateField()
    preferred_delivery_at = models.DateTimeField(null=True, blank=True)
    usd_to_qar_rate = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=Decimal("3.6400"),
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    quotation_valid_hours = models.PositiveSmallIntegerField(default=48)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-order_deadline",)

    def __str__(self):
        return f"{self.code} - {self.name}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = f"SHP-{timezone.localdate():%Y%m%d}-{uuid4().hex[:8].upper()}"
        if not self.name:
            origin = self.origin_country.strip() or "Weekly"
            departure = self.departure_date.strftime("%d %b %Y")
            self.name = f"{origin} fresh produce shipment - {departure}"
        super().save(*args, **kwargs)

    @property
    def is_accepting_orders(self):
        return self.status == self.Status.OPEN and timezone.now() < self.order_deadline


class WeeklyCapacity(models.Model):
    shipment = models.ForeignKey(
        ShipmentWeek, on_delete=models.CASCADE, related_name="capacities"
    )
    product = models.ForeignKey(
        ProduceProduct, on_delete=models.PROTECT, related_name="weekly_capacities"
    )
    planned_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    selling_price_qar_per_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("shipment", "product"), name="unique_weekly_product_capacity"
            )
        ]
        ordering = ("product__name",)

    @property
    def price_per_kg(self):
        if self.selling_price_qar_per_kg is not None:
            return self.selling_price_qar_per_kg
        return self.product.selling_price_qar_per_kg

    @property
    def reserved_kg(self):
        return (
            QuotationLine.objects.filter(
                quotation__shipment=self.shipment,
                product=self.product,
            )
            .filter(
                models.Q(quotation__status=Quotation.Status.CONFIRMED)
                | models.Q(
                    quotation__status__in=(
                        Quotation.Status.ISSUED,
                        Quotation.Status.ACCEPTED,
                    ),
                    quotation__expires_at__gte=timezone.now(),
                )
            )
            .exclude(quotation__sales_order__status=SalesOrder.Status.CANCELLED)
            .aggregate(total=Sum("actual_quantity_kg"))["total"]
            or Decimal("0")
        )

    @property
    def remaining_kg(self):
        return max(self.planned_kg - self.reserved_kg, Decimal("0"))


class CustomerCredit(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="preorder_credit"
    )
    email = models.EmailField(unique=True)
    company_name = models.CharField(max_length=180)
    credit_limit_qar = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("1000.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    allowed_terms = models.CharField(max_length=40, default="cod")
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("company_name",)

    @property
    def outstanding_qar(self):
        return (
            Invoice.objects.filter(
                quotation__customer_email__iexact=self.email,
                status=Invoice.Status.ISSUED,
            ).aggregate(total=Sum("balance_due_qar"))["total"]
            or Decimal("0")
        )

    @property
    def available_credit_qar(self):
        return max(self.credit_limit_qar - self.outstanding_qar, Decimal("0"))


class Quotation(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Quotation requested"
        ISSUED = "issued", "Quotation issued"
        ACCEPTED = "accepted", "Awaiting administrator confirmation"
        CONFIRMED = "confirmed", "Order confirmed"
        EXPIRED = "expired", "Expired"
        CLOSED = "closed", "Closed"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    class DeliveryOption(models.TextChoices):
        PICKUP = "pickup", "Collect from designated pickup location"
        SCHEDULED = "scheduled", "FindPoint scheduled delivery"
        CUSTOMER_COLLECTION = "customer_collection", "Customer-arranged collection"
        AGREED_WINDOW = "agreed_window", "Delivery at an agreed time window"

    class PaymentTerms(models.TextChoices):
        COD = "cod", "Cash on delivery"
        NET_7 = "net_7", "Net 7"
        NET_15 = "net_15", "Net 15"
        BANK_TRANSFER = "bank_transfer", "Bank transfer"
        CASH = "cash", "Cash"

    reference = models.CharField(max_length=30, unique=True, editable=False)
    access_token = models.UUIDField(default=uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="preorder_quotations"
    )
    shipment = models.ForeignKey(
        ShipmentWeek, on_delete=models.PROTECT, related_name="quotations"
    )
    company_name = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField()
    customer_email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=30)
    delivery_address = models.TextField()
    delivery_option = models.CharField(
        max_length=30, choices=DeliveryOption.choices, default=DeliveryOption.SCHEDULED
    )
    delivery_window = models.CharField(max_length=160, blank=True)
    preferred_delivery_at = models.DateTimeField(null=True, blank=True)
    delivery_charge_qar = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    payment_terms = models.CharField(
        max_length=20, choices=PaymentTerms.choices, default=PaymentTerms.COD
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=1)
    terms_snapshot = models.TextField(blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    rounding_approved_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="closed_preorder_quotations",
    )
    closure_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f"FPT-Q-{timezone.now().year}-{uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def subtotal_qar(self):
        return sum((line.line_total_qar for line in self.lines.all()), Decimal("0"))

    @property
    def total_qar(self):
        return self.subtotal_qar + self.delivery_charge_qar

    @property
    def is_expired(self):
        return self.expires_at is not None and timezone.now() > self.expires_at

    def expire_if_needed(self):
        if self.status in (self.Status.ISSUED, self.Status.ACCEPTED) and self.is_expired:
            self.status = self.Status.EXPIRED
            self.save(update_fields=["status", "updated_at"])


class QuotationLine(models.Model):
    class OrderingPolicy(models.TextChoices):
        FULL_BOX = "full_box", "Full-box order"
        EXACT_WEIGHT = "exact_weight", "Exact packed weight"

    quotation = models.ForeignKey(
        Quotation, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        ProduceProduct, on_delete=models.PROTECT, related_name="quotation_lines"
    )
    requested_quantity_kg = models.DecimalField(max_digits=10, decimal_places=2)
    box_weight_kg = models.DecimalField(max_digits=8, decimal_places=2)
    boxes = models.PositiveIntegerField()
    actual_quantity_kg = models.DecimalField(max_digits=10, decimal_places=2)
    ordering_policy = models.CharField(
        max_length=20, choices=OrderingPolicy.choices, default=OrderingPolicy.FULL_BOX
    )
    unit_price_qar_per_kg = models.DecimalField(max_digits=10, decimal_places=2)
    rounding_difference_kg = models.DecimalField(max_digits=10, decimal_places=2)
    line_total_qar = models.DecimalField(max_digits=12, decimal_places=2)

    @property
    def quantity_display(self):
        return f"{self.actual_quantity_kg:g} kg / {self.boxes} box(es)"


class QuotationAcceptance(models.Model):
    class Method(models.TextChoices):
        SIGNED_QUOTATION = "signed_quotation", "Signed and stamped quotation"
        PURCHASE_ORDER = "purchase_order", "PO / LPO"
        DIGITAL = "digital", "Digital acceptance"

    quotation = models.OneToOneField(
        Quotation, on_delete=models.CASCADE, related_name="acceptance"
    )
    method = models.CharField(max_length=30, choices=Method.choices)
    accepted_name = models.CharField(max_length=120)
    designation = models.CharField(max_length=120)
    company_name = models.CharField(max_length=180)
    accepted_terms = models.TextField()
    quotation_version = models.PositiveIntegerField()
    document = models.FileField(upload_to="preorders/acceptances/%Y/%m/", blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    accepted_at = models.DateTimeField(auto_now_add=True)


class SalesOrder(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Order confirmed"
        CONSOLIDATED = "consolidated", "Shipment consolidated"
        IN_TRANSIT = "in_transit", "In transit"
        ARRIVED = "arrived", "Arrived"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.CharField(max_length=30, unique=True, editable=False)
    quotation = models.OneToOneField(
        Quotation, on_delete=models.PROTECT, related_name="sales_order"
    )
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.CONFIRMED)
    confirmed_by = models.ForeignKey(
        User, on_delete=models.PROTECT, null=True, related_name="confirmed_preorders"
    )
    supplier_po_reference = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f"FPT-SO-{timezone.now().year}-{uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)


class SalesOrderItem(models.Model):
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(ProduceProduct, on_delete=models.PROTECT)
    actual_quantity_kg = models.DecimalField(max_digits=10, decimal_places=2)
    boxes = models.PositiveIntegerField()
    unit_price_qar_per_kg = models.DecimalField(max_digits=10, decimal_places=2)
    line_total_qar = models.DecimalField(max_digits=12, decimal_places=2)


class ShipmentEvent(models.Model):
    order = models.ForeignKey(
        SalesOrder, on_delete=models.CASCADE, related_name="tracking_events"
    )
    status = models.CharField(max_length=30, choices=SalesOrder.Status.choices)
    description = models.CharField(max_length=240)
    location = models.CharField(max_length=160, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-occurred_at",)


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.CharField(max_length=30, unique=True, editable=False)
    quotation = models.OneToOneField(
        Quotation, on_delete=models.PROTECT, related_name="invoice"
    )
    invoice_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    total_qar = models.DecimalField(max_digits=12, decimal_places=2)
    balance_due_qar = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ISSUED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f"FPT-INV-{timezone.now().year}-{uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=20, choices=Quotation.PaymentTerms.choices)
    amount_qar = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    transaction_reference = models.CharField(max_length=120, blank=True)
    receipt_number = models.CharField(max_length=120, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

