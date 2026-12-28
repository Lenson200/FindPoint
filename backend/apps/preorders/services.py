from decimal import Decimal, ROUND_CEILING
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    CustomerCredit,
    Invoice,
    Quotation,
    QuotationLine,
    SalesOrder,
    SalesOrderItem,
)


def calculate_line(
    capacity,
    requested_quantity_kg,
    ordering_policy,
    available_addition_kg=Decimal("0"),
):
    requested = Decimal(str(requested_quantity_kg))
    if requested <= 0:
        raise ValidationError("Quantity must be greater than zero.")
    if ordering_policy not in QuotationLine.OrderingPolicy.values:
        raise ValidationError("Select a valid ordering policy.")
    box_weight = capacity.product.box_weight_kg
    boxes = int((requested / box_weight).to_integral_value(rounding=ROUND_CEILING))
    if ordering_policy == QuotationLine.OrderingPolicy.FULL_BOX:
        actual = box_weight * boxes
    else:
        actual = requested
    difference = actual - requested
    unit_price = capacity.price_per_kg
    available = capacity.remaining_kg + available_addition_kg
    if available < actual:
        raise ValidationError(
            f"Only {available} kg of {capacity.product.name} remains available."
        )
    return {
        "product": capacity.product,
        "requested_quantity_kg": requested,
        "box_weight_kg": box_weight,
        "boxes": boxes,
        "actual_quantity_kg": actual,
        "ordering_policy": ordering_policy,
        "unit_price_qar_per_kg": unit_price,
        "rounding_difference_kg": difference,
        "line_total_qar": (actual * unit_price).quantize(Decimal("0.01")),
    }


def default_quotation_terms(quotation):
    return (
        "Quantities are subject to the approved rounding policy shown on each line. "
        f"Payment terms: {quotation.get_payment_terms_display()}. "
        f"Delivery: {quotation.get_delivery_option_display()}. "
        "Prices are valid only until the quotation expiry and subject to the stated shipment week."
    )


def _reserved_by_quotation(capacity, quotation):
    return (
        quotation.lines.filter(product=capacity.product).aggregate(
            total=Sum("actual_quantity_kg")
        )["total"]
        or Decimal("0")
    )


def issue_quotation(quotation):
    with transaction.atomic():
        locked = (
            Quotation.objects.select_for_update()
            .select_related("shipment")
            .get(pk=quotation.pk)
        )
        if locked.status != Quotation.Status.DRAFT:
            raise ValidationError("This quotation has already been issued.")
        if not locked.shipment.is_accepting_orders:
            raise ValidationError("This weekly shipment is not accepting new quotations.")
        quantities = list(
            locked.lines.values("product_id").annotate(
                required=Sum("actual_quantity_kg")
            )
        )
        if not quantities:
            raise ValidationError("Add at least one product.")
        capacities = {
            capacity.product_id: capacity
            for capacity in locked.shipment.capacities.select_for_update().filter(
                product_id__in=[quantity["product_id"] for quantity in quantities]
            )
        }
        for quantity in quantities:
            capacity = capacities.get(quantity["product_id"])
            if capacity is None or not capacity.is_enabled:
                raise ValidationError(
                    "One of the selected products is no longer available for this shipment."
                )
            if capacity.remaining_kg < quantity["required"]:
                raise ValidationError(
                    f"Only {capacity.remaining_kg} kg of {capacity.product.name} remains available."
                )
        validate_payment_terms(locked)
        locked.status = Quotation.Status.ISSUED
        locked.version += 1 if locked.issued_at else 0
        locked.issued_at = timezone.now()
        locked.expires_at = min(
            locked.issued_at
            + timedelta(hours=locked.shipment.quotation_valid_hours),
            locked.shipment.order_deadline,
        )
        locked.rounding_approved_at = timezone.now()
        locked.terms_snapshot = default_quotation_terms(locked)
        locked.save(
            update_fields=[
                "status",
                "version",
                "issued_at",
                "expires_at",
                "rounding_approved_at",
                "terms_snapshot",
                "updated_at",
            ]
        )
        quotation.refresh_from_db()


def update_quotation_quantities(quotation, submitted_lines):
    with transaction.atomic():
        locked = (
            Quotation.objects.select_for_update()
            .select_related("shipment")
            .get(pk=quotation.pk)
        )
        if locked.status not in (Quotation.Status.DRAFT, Quotation.Status.ISSUED):
            raise ValidationError(
                "Only draft or issued quotations can have quantities edited."
            )
        if not locked.shipment.is_accepting_orders:
            raise ValidationError(
                "This shipment is no longer accepting quotation changes."
            )
        capacities = {
            capacity.product_id: capacity
            for capacity in locked.shipment.capacities.select_for_update().filter(
                is_enabled=True, product__is_active=True
            ).select_related("product")
        }
        existing_lines = {
            line.product_id: line
            for line in locked.lines.select_for_update()
        }
        calculated = []
        for capacity_id, quantity, policy in submitted_lines:
            capacity = next(
                (
                    item
                    for item in capacities.values()
                    if str(item.pk) == str(capacity_id)
                ),
                None,
            )
            if capacity is None:
                raise ValidationError(
                    "One of the selected products is no longer available."
                )
            existing = existing_lines.get(capacity.product_id)
            available_addition = (
                existing.actual_quantity_kg
                if existing is not None and locked.status == Quotation.Status.ISSUED
                else Decimal("0")
            )
            calculated.append(
                calculate_line(
                    capacity,
                    quantity,
                    policy,
                    available_addition_kg=available_addition,
                )
            )
        if not calculated:
            raise ValidationError("Add a quantity for at least one product.")
        locked.lines.all().delete()
        QuotationLine.objects.bulk_create(
            [QuotationLine(quotation=locked, **line) for line in calculated]
        )
        locked.status = Quotation.Status.DRAFT
        locked.expires_at = None
        locked.rounding_approved_at = None
        locked.terms_snapshot = ""
        locked.save(
            update_fields=[
                "status",
                "expires_at",
                "rounding_approved_at",
                "terms_snapshot",
                "updated_at",
            ]
        )


def validate_payment_terms(quotation):
    if quotation.payment_terms not in (
        Quotation.PaymentTerms.NET_7,
        Quotation.PaymentTerms.NET_15,
    ):
        return
    credit = CustomerCredit.objects.filter(
        email__iexact=quotation.customer_email, is_approved=True
    ).first()
    if credit is None:
        raise ValidationError("Net 7 and Net 15 terms require administrator credit approval.")
    allowed = {term for term in credit.allowed_terms.split(",") if term}
    if quotation.payment_terms not in allowed:
        raise ValidationError("This customer is not approved for the selected credit terms.")
    if credit.available_credit_qar < quotation.total_qar:
        raise ValidationError("The requested credit order exceeds the customer's available limit.")


def accept_quotation(quotation):
    quotation.expire_if_needed()
    if quotation.status == Quotation.Status.EXPIRED or quotation.is_expired:
        raise ValidationError("This quotation has expired. Request a new quotation.")
    if quotation.status != Quotation.Status.ISSUED:
        raise ValidationError("This quotation cannot be accepted in its current state.")
    validate_payment_terms(quotation)
    quotation.status = Quotation.Status.ACCEPTED
    quotation.accepted_at = timezone.now()
    quotation.save(update_fields=["status", "accepted_at", "updated_at"])


def confirm_quotation(quotation, confirmed_by):
    with transaction.atomic():
        locked = Quotation.objects.select_for_update().get(pk=quotation.pk)
        if locked.status != Quotation.Status.ACCEPTED:
            raise ValidationError("Only accepted quotations can be confirmed.")
        if locked.is_expired:
            raise ValidationError("This quotation has expired.")
        validate_payment_terms(locked)
        quantities = locked.lines.values("product_id").annotate(
            required=Sum("actual_quantity_kg")
        )
        capacities = {
            capacity.product_id: capacity
            for capacity in locked.shipment.capacities.select_for_update().filter(
                product_id__in=[row["product_id"] for row in quantities]
            )
        }
        for quantity in quantities:
            capacity = capacities.get(quantity["product_id"])
            if capacity is None:
                raise ValidationError("Insufficient weekly capacity remains for this order.")
            already_reserved = _reserved_by_quotation(capacity, locked)
            if capacity.remaining_kg + already_reserved < quantity["required"]:
                raise ValidationError("Insufficient weekly capacity remains for this order.")
        if hasattr(locked, "sales_order"):
            return locked.sales_order
        order = SalesOrder.objects.create(
            quotation=locked,
            confirmed_by=confirmed_by,
            status=SalesOrder.Status.CONFIRMED,
        )
        SalesOrderItem.objects.bulk_create(
            [
                SalesOrderItem(
                    order=order,
                    product=line.product,
                    actual_quantity_kg=line.actual_quantity_kg,
                    boxes=line.boxes,
                    unit_price_qar_per_kg=line.unit_price_qar_per_kg,
                    line_total_qar=line.line_total_qar,
                )
                for line in locked.lines.select_related("product")
            ]
        )
        locked.status = Quotation.Status.CONFIRMED
        locked.confirmed_at = timezone.now()
        locked.save(update_fields=["status", "confirmed_at", "updated_at"])
        due_days = {
            Quotation.PaymentTerms.NET_7: 7,
            Quotation.PaymentTerms.NET_15: 15,
        }.get(locked.payment_terms, 0)
        Invoice.objects.create(
            quotation=locked,
            due_date=timezone.localdate() + timedelta(days=due_days),
            total_qar=locked.total_qar,
            balance_due_qar=locked.total_qar,
        )
        return order


def close_quotation(quotation, closed_by, reason):
    reason = reason.strip()
    if not reason:
        raise ValidationError("Enter a reason for closing this quotation.")
    if quotation.status in (
        Quotation.Status.CONFIRMED,
        Quotation.Status.CLOSED,
        Quotation.Status.CANCELLED,
        Quotation.Status.REJECTED,
    ):
        raise ValidationError("This quotation cannot be closed in its current state.")
    quotation.status = Quotation.Status.CLOSED
    quotation.closed_at = timezone.now()
    quotation.closed_by = closed_by
    quotation.closure_reason = reason
    quotation.save(
        update_fields=[
            "status",
            "closed_at",
            "closed_by",
            "closure_reason",
            "updated_at",
        ]
    )
    return quotation

