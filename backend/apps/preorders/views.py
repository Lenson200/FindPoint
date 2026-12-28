import csv
import json
import logging
from decimal import Decimal, InvalidOperation
from smtplib import SMTPException

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from google.api_core.exceptions import GoogleAPIError
from reportlab.platypus.doctemplate import LayoutError

from .forms import AcceptanceForm, ProductForm, QuotationDetailsForm, ShipmentForm
from .models import (
    CustomerCredit,
    Invoice,
    Payment,
    ProduceProduct,
    Quotation,
    QuotationAcceptance,
    QuotationLine,
    SalesOrder,
    SalesOrderItem,
    ShipmentEvent,
    ShipmentWeek,
    WeeklyCapacity,
)
from .pdf import (
    delivery_note_pdf,
    invoice_pdf,
    quotation_pdf,
    sales_order_pdf,
    supplier_purchase_pdf,
)
from .services import (
    accept_quotation,
    calculate_line,
    close_quotation,
    confirm_quotation,
    issue_quotation,
    update_quotation_quantities,
)
from .emails import send_quotation, send_sales_order_confirmation

logger = logging.getLogger(__name__)
client_error_logger = logging.getLogger("apps.preorders.client")


def staff_only(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def home(request):
    open_weeks = ShipmentWeek.objects.filter(
        status=ShipmentWeek.Status.OPEN,
        order_deadline__gt=timezone.now(),
    ).prefetch_related("capacities__product")
    return render(
        request,
        "preorders/customer/home.html",
        {"shipments": open_weeks, "account": request.user if request.user.is_authenticated else None},
    )


@csrf_exempt
def client_error(request):
    if request.method != "POST":
        return HttpResponse(status=405)
    content_length = request.META.get("CONTENT_LENGTH")
    if content_length and int(content_length) > 512:
        return HttpResponse(status=413)
    try:
        body = json.loads(request.body or b"{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponse(status=400)
    source = body.get("source") if isinstance(body, dict) else None
    if source not in {
        "window-error",
        "unhandled-rejection",
        "preorder-form-error",
    }:
        return HttpResponse(status=400)
    origin = request.headers.get("Origin")
    if origin:
        expected = f"{request.scheme}://{request.get_host()}"
        if origin.rstrip("/") != expected:
            return HttpResponse(status=403)
    client_error_logger.error(
        "Preorder client error",
        extra={"request": request, "client_source": source},
    )
    return HttpResponse(status=204)


def start_quotation(request, shipment_id):
    shipment = get_object_or_404(ShipmentWeek, pk=shipment_id)
    capacities = shipment.capacities.filter(
        is_enabled=True, product__is_active=True
    ).select_related("product")
    if not shipment.is_accepting_orders or not capacities.exists():
        messages.error(request, "This shipment is not currently accepting pre-orders.")
        return redirect("preorders:home")
    details = QuotationDetailsForm(request.POST or None)
    errors = []
    calculated = []
    if request.method == "POST":
        for capacity in capacities:
            raw = request.POST.get(f"quantity_{capacity.pk}", "").strip()
            policy = request.POST.get(
                f"policy_{capacity.pk}", "full_box"
            )
            if not raw:
                continue
            try:
                calculated.append(calculate_line(capacity, raw, policy))
            except (InvalidOperation, ValidationError) as error:
                errors.append(str(error))
        if not calculated:
            errors.append("Add a quantity for at least one product.")
        if details.is_valid() and not errors:
            data = details.cleaned_data
            try:
                with transaction.atomic():
                    quotation = Quotation.objects.create(
                        user=request.user if request.user.is_authenticated else None,
                        shipment=shipment,
                        company_name=data["company_name"],
                        contact_name=data["contact_name"],
                        contact_email=data["customer_email"],
                        customer_email=data["customer_email"],
                        phone=data["phone"],
                        delivery_address=data["delivery_address"],
                        delivery_option=data["delivery_option"],
                        delivery_window=data["delivery_window"],
                        preferred_delivery_at=shipment.preferred_delivery_at,
                        payment_terms=data["payment_terms"],
                    )
                    CustomerCredit.objects.get_or_create(
                        email=data["customer_email"].lower(),
                        defaults={
                            "user": request.user if request.user.is_authenticated else None,
                            "company_name": data["company_name"],
                            "credit_limit_qar": Decimal("1000.00"),
                            "allowed_terms": "cod",
                            "is_approved": False,
                        },
                    )
                    QuotationLine.objects.bulk_create(
                        [QuotationLine(quotation=quotation, **line) for line in calculated]
                    )
                return redirect(
                    "preorders:quotation",
                    quotation.reference,
                    quotation.access_token,
                )
            except ValidationError as error:
                errors.append(str(error))
    return render(
        request,
        "preorders/customer/start.html",
        {
            "shipment": shipment,
            "capacities": capacities,
            "details": details,
            "errors": errors,
        },
    )


def quotation_detail(request, reference, token):
    quotation = get_object_or_404(
        Quotation.objects.select_related("shipment").prefetch_related(
            "lines__product", "acceptance"
        ),
        reference=reference,
        access_token=token,
    )
    quotation.expire_if_needed()
    capacities = []
    if quotation.status in (Quotation.Status.DRAFT, Quotation.Status.ISSUED):
        current_lines = {
            line.product_id: line
            for line in quotation.lines.all()
        }
        capacities = list(
            quotation.shipment.capacities.filter(
                is_enabled=True, product__is_active=True
            ).select_related("product")
        )
        for capacity in capacities:
            line = current_lines.get(capacity.product_id)
            capacity.current_quantity = line.requested_quantity_kg if line else ""
            capacity.current_policy = (
                line.ordering_policy
                if line
                else QuotationLine.OrderingPolicy.FULL_BOX
            )
    return render(
        request,
        "preorders/customer/quotation.html",
        {
            "quotation": quotation,
            "is_expired": quotation.is_expired,
            "editable_capacities": capacities,
        },
    )


def quotation_download(request, reference, token):
    quotation = get_object_or_404(
        Quotation.objects.select_related("shipment").prefetch_related("lines__product"),
        reference=reference,
        access_token=token,
    )
    if quotation.status == Quotation.Status.DRAFT or not quotation.issued_at:
        return HttpResponse("Quotation is not available.", status=409)
    response = HttpResponse(quotation_pdf(quotation), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{quotation.reference}.pdf"'
    return response


def edit_quotation_view(request, reference, token):
    if request.method != "POST":
        return redirect("preorders:quotation", reference, token)
    quotation = get_object_or_404(
        Quotation.objects.select_related("shipment"),
        reference=reference,
        access_token=token,
    )
    submitted_lines = []
    for capacity in quotation.shipment.capacities.filter(
        is_enabled=True, product__is_active=True
    ):
        raw = request.POST.get(f"quantity_{capacity.pk}", "").strip()
        if not raw:
            continue
        submitted_lines.append(
            (
                capacity.pk,
                raw,
                request.POST.get(
                    f"policy_{capacity.pk}", QuotationLine.OrderingPolicy.FULL_BOX
                ),
            )
        )
    try:
        update_quotation_quantities(quotation, submitted_lines)
        messages.success(
            request,
            "Quantities updated. Review and regenerate the quotation when ready.",
        )
    except (InvalidOperation, ValidationError) as error:
        messages.error(request, str(error))
    return redirect("preorders:quotation", reference, token)


def issue_quotation_view(request, reference, token):
    if request.method != "POST":
        return redirect("preorders:quotation", reference, token)
    quotation = get_object_or_404(
        Quotation.objects.select_related("shipment").prefetch_related("lines__product"),
        reference=reference,
        access_token=token,
    )
    if request.POST.get("approve_rounding") != "on":
        messages.error(request, "Approve the displayed rounding and quantities first.")
        return redirect("preorders:quotation", reference, token)
    try:
        with transaction.atomic():
            issue_quotation(quotation)
            pdf_content = quotation_pdf(quotation)
    except ValidationError as error:
        messages.error(request, str(error))
        return redirect("preorders:quotation", quotation.reference, quotation.access_token)
    except Exception:
        logger.exception(
            "Could not generate quotation PDF %s", quotation.reference
        )
        messages.error(
            request,
            "The quotation PDF could not be generated. Please try again or contact support.",
        )
        return redirect("preorders:quotation", quotation.reference, quotation.access_token)
    try:
        send_quotation(request, quotation, pdf_content=pdf_content)
    except (SMTPException, OSError):
        logger.exception(
            "Quotation %s was generated but email delivery failed",
            quotation.reference,
        )
        messages.warning(
            request,
            "Quotation generated. Email delivery failed, but you can download the PDF here.",
        )
    else:
        messages.success(request, "Quotation generated and sent to your email address.")
    return redirect("preorders:quotation", quotation.reference, quotation.access_token)


def accept_quotation_view(request, reference, token):
    quotation = get_object_or_404(Quotation, reference=reference, access_token=token)
    form = AcceptanceForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                accept_quotation(quotation)
                data = form.cleaned_data
                QuotationAcceptance.objects.create(
                    quotation=quotation,
                    method=data["method"],
                    accepted_name=data["accepted_name"],
                    designation=data["designation"],
                    company_name=data["company_name"],
                    accepted_terms=quotation.terms_snapshot,
                    quotation_version=quotation.version,
                    document=data.get("document"),
                    ip_address=request.META.get("REMOTE_ADDR"),
                    user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
                )
            messages.success(
                request,
                "Your acceptance was received. FindPoint will validate and confirm the order.",
            )
            return redirect(
                "preorders:quotation", quotation.reference, quotation.access_token
            )
        except ValidationError as error:
            form.add_error(None, str(error))
    return render(
        request,
        "preorders/customer/accept.html",
        {"quotation": quotation, "form": form},
    )


@login_required(login_url="/account")
def quotation_history(request):
    Quotation.objects.filter(
        customer_email__iexact=request.user.email, user__isnull=True
    ).update(user=request.user)
    quotations = Quotation.objects.filter(
        Q(user=request.user) | Q(customer_email__iexact=request.user.email)
    ).select_related("shipment")
    counts = {
        "all": quotations.count(),
        "active": quotations.filter(
            status__in=(Quotation.Status.DRAFT, Quotation.Status.ISSUED)
        ).count(),
        "pending": quotations.filter(status=Quotation.Status.ACCEPTED).count(),
        "completed": quotations.filter(status=Quotation.Status.CONFIRMED).count(),
        "closed": quotations.filter(
            status__in=(
                Quotation.Status.CLOSED,
                Quotation.Status.EXPIRED,
                Quotation.Status.REJECTED,
                Quotation.Status.CANCELLED,
            )
        ).count(),
    }
    selected_status = request.GET.get("status")
    status_groups = {
        "active": (Quotation.Status.DRAFT, Quotation.Status.ISSUED),
        "pending": (Quotation.Status.ACCEPTED,),
        "completed": (Quotation.Status.CONFIRMED,),
        "closed": (
            Quotation.Status.CLOSED,
            Quotation.Status.EXPIRED,
            Quotation.Status.REJECTED,
            Quotation.Status.CANCELLED,
        ),
    }
    if selected_status in status_groups:
        quotations = quotations.filter(status__in=status_groups[selected_status])
    return render(
        request,
        "preorders/customer/history.html",
        {
            "quotations": quotations,
            "counts": counts,
            "customer_profile": getattr(request.user, "customer_profile", None),
        },
    )

@login_required(login_url="/account")
@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def operations_dashboard(request):
    active_shipments = ShipmentWeek.objects.exclude(
        status__in=(ShipmentWeek.Status.COMPLETED,)
    )
    pending = Quotation.objects.filter(status=Quotation.Status.ACCEPTED).select_related(
        "shipment"
    )
    issued = Quotation.objects.filter(status=Quotation.Status.ISSUED).count()
    orders = SalesOrder.objects.exclude(status=SalesOrder.Status.CANCELLED)
    return render(
        request,
        "preorders/operations/dashboard.html",
        {
            "active_shipments": active_shipments,
            "pending_quotations": pending[:20],
            "counts": {
                "open_shipments": active_shipments.filter(status=ShipmentWeek.Status.OPEN).count(),
                "pending_quotes": pending.count(),
                "issued_quotes": issued,
                "active_orders": orders.exclude(status=SalesOrder.Status.DELIVERED).count(),
            },
        },
    )

@login_required(login_url="/account")
@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def shipment_management(request, shipment_id=None):
    shipment = (
        get_object_or_404(ShipmentWeek, pk=shipment_id) if shipment_id else None
    )
    form = ShipmentForm(request.POST or None, instance=shipment)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Shipment week saved.")
        return redirect("preorders:operations-dashboard")
    return render(
        request,
        "preorders/operations/shipment_form.html",
        {"form": form, "shipment": shipment, "shipments": ShipmentWeek.objects.all()},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def capacity_management(request, shipment_id):
    shipment = get_object_or_404(
        ShipmentWeek.objects.prefetch_related("capacities__product"), pk=shipment_id
    )
    if request.method == "POST":
        errors = []
        updates = []
        existing = {
            capacity.product_id: capacity
            for capacity in shipment.capacities.select_related("product")
        }
        products = list(ProduceProduct.objects.filter(is_active=True))
        for product in products:
            try:
                planned = Decimal(request.POST.get(f"planned_{product.pk}", "0") or "0")
                price = Decimal(
                    request.POST.get(f"price_{product.pk}") or product.selling_price_qar_per_kg
                )
            except InvalidOperation:
                errors.append("Enter valid capacity and price values.")
                continue
            if planned < 0 or price < 0:
                errors.append("Capacity and price cannot be negative.")
                continue
            capacity = existing.get(product.pk) or WeeklyCapacity(
                shipment=shipment, product=product
            )
            if planned < capacity.reserved_kg:
                errors.append(
                    f"{product.name} cannot be reduced below {capacity.reserved_kg} kg already reserved."
                )
                continue
            capacity.planned_kg = planned
            capacity.selling_price_qar_per_kg = price
            capacity.is_enabled = planned > 0
            updates.append(capacity)
        if not errors:
            with transaction.atomic():
                WeeklyCapacity.objects.bulk_create(
                    [capacity for capacity in updates if capacity.pk is None],
                )
                WeeklyCapacity.objects.bulk_update(
                    [capacity for capacity in updates if capacity.pk is not None],
                    ["planned_kg", "selling_price_qar_per_kg", "is_enabled"],
                )
            messages.success(request, "Weekly capacities and selling prices updated.")
            return redirect("preorders:operations-capacity", shipment_id)
        for error in dict.fromkeys(errors):
            messages.error(request, error)
    capacities = {
        capacity.product_id: capacity
        for capacity in shipment.capacities.select_related("product")
    }
    rows = [
        (product, capacities.get(product.pk))
        for product in ProduceProduct.objects.filter(is_active=True)
    ]
    return render(
        request,
        "preorders/operations/capacity.html",
        {"shipment": shipment, "rows": rows},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def product_management(request, product_id=None):
    product = (
        get_object_or_404(ProduceProduct, pk=product_id) if product_id else None
    )
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Pre-order product saved.")
        return redirect("preorders:operations-products")
    return render(
        request,
        "preorders/operations/products.html",
        {"form": form, "products": ProduceProduct.objects.all()},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def quotation_queue(request):
    for quotation in Quotation.objects.filter(
        status__in=(Quotation.Status.ISSUED, Quotation.Status.ACCEPTED),
        expires_at__lt=timezone.now(),
    ):
        quotation.expire_if_needed()
    quotations = Quotation.objects.select_related("shipment", "sales_order").prefetch_related(
        "acceptance"
    )
    status = request.GET.get("status")
    if status in Quotation.Status.values:
        quotations = quotations.filter(status=status)
    if request.GET.get("scope") == "active_sales":
        quotations = quotations.filter(
            status=Quotation.Status.CONFIRMED,
        ).exclude(
            sales_order__status__in=(
                SalesOrder.Status.DELIVERED,
                SalesOrder.Status.CANCELLED,
            )
        )
    query = request.GET.get("q", "").strip()
    if query:
        quotations = quotations.filter(
            Q(reference__icontains=query)
            | Q(company_name__icontains=query)
            | Q(customer_email__icontains=query)
            | Q(shipment__code__icontains=query)
        )
    return render(
        request,
        "preorders/operations/quotations.html",
        {"quotations": quotations},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def quotation_review(request, quotation_id):
    quotation = get_object_or_404(
        Quotation.objects.select_related("shipment")
        .prefetch_related("lines__product", "acceptance")
        .select_related("sales_order"),
        pk=quotation_id,
    )
    if request.method == "POST":
        action = request.POST.get("action", "confirm")
        try:
            if action == "close":
                close_quotation(
                    quotation,
                    request.user,
                    request.POST.get("closure_reason", ""),
                )
                messages.success(request, "Quotation closed and removed from the active queue.")
            else:
                with transaction.atomic():
                    quotation.expire_if_needed()
                    if (
                        action == "process-sales"
                        and quotation.status in (
                            Quotation.Status.DRAFT,
                            Quotation.Status.ISSUED,
                        )
                    ):
                        if quotation.status == Quotation.Status.DRAFT:
                            issue_quotation(quotation)
                        quotation.refresh_from_db()
                        quotation.status = Quotation.Status.ACCEPTED
                        quotation.accepted_at = timezone.now()
                        quotation.save(
                            update_fields=["status", "accepted_at", "updated_at"]
                        )
                    order = confirm_quotation(quotation, request.user)
                messages.success(request, "Sales order confirmed and capacity reserved.")
                if action == "process-sales":
                    try:
                        send_sales_order_confirmation(request, order)
                    except (SMTPException, OSError):
                        logger.exception(
                            "Sales order confirmation email failed for %s",
                            order.reference,
                        )
                        messages.warning(
                            request,
                            "Sales order created, but the confirmation email could not be sent.",
                        )
                    else:
                        messages.success(
                            request,
                            "Sales order created and emailed to the customer.",
                        )
            return redirect("preorders:operations-quotations")
        except ValidationError as error:
            messages.error(request, str(error))
    return render(
        request,
        "preorders/operations/quotation_review.html",
        {"quotation": quotation},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def acceptance_document_download(request, quotation_id):
    quotation = get_object_or_404(
        Quotation.objects.select_related("acceptance"), pk=quotation_id
    )
    try:
        acceptance = quotation.acceptance
    except QuotationAcceptance.DoesNotExist:
        return HttpResponse("No acceptance evidence is available.", status=404)
    if not acceptance.document:
        return HttpResponse("No acceptance evidence is available.", status=404)
    try:
        document = acceptance.document.open("rb")
    except (FileNotFoundError, OSError, GoogleAPIError):
        logger.exception(
            "Acceptance document for quotation %s could not be opened",
            quotation.reference,
        )
        return HttpResponse(
            "The uploaded acceptance document is unavailable. "
            "Contact the customer to upload it again.",
            status=404,
        )
    return FileResponse(
        document,
        as_attachment=True,
        filename=acceptance.document.name.rsplit("/", 1)[-1],
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def consolidation(request, shipment_id):
    shipment = get_object_or_404(ShipmentWeek, pk=shipment_id)
    rows = (
        SalesOrderItem.objects.filter(
            order__quotation__shipment=shipment,
            order__quotation__status=Quotation.Status.CONFIRMED,
        )
        .exclude(order__status=SalesOrder.Status.CANCELLED)
        .values("product__name", "product__box_weight_kg")
        .annotate(quantity=Sum("actual_quantity_kg"), boxes=Sum("boxes"))
        .order_by("product__name")
    )
    return render(
        request,
        "preorders/operations/consolidation.html",
        {"shipment": shipment, "rows": rows},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def supplier_purchase_download(request, shipment_id):
    shipment = get_object_or_404(ShipmentWeek, pk=shipment_id)
    response = HttpResponse(supplier_purchase_pdf(shipment), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="supplier-po-{shipment.code}.pdf"'
    return response


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def sales_order_download(request, order_id):
    order = get_object_or_404(
        SalesOrder.objects.select_related("quotation__shipment"), pk=order_id
    )
    response = HttpResponse(sales_order_pdf(order), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{order.reference}.pdf"'
    return response


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def delivery_note_download(request, order_id):
    order = get_object_or_404(
        SalesOrder.objects.select_related("quotation__shipment"), pk=order_id
    )
    response = HttpResponse(delivery_note_pdf(order), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="delivery-note-{order.reference}.pdf"'
    return response


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def invoice_download(request, invoice_id):
    invoice = get_object_or_404(
        Invoice.objects.select_related("quotation__shipment"), pk=invoice_id
    )
    try:
        content = invoice_pdf(invoice)
    except (AttributeError, LayoutError, OSError, TypeError, ValueError):
        logger.exception("Invoice PDF generation failed for %s", invoice.reference)
        return HttpResponse(
            "The invoice PDF could not be generated. Please try again or contact support.",
            status=503,
        )
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{invoice.reference}.pdf"'
    return response


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def order_tracking(request, order_id):
    order = get_object_or_404(
        SalesOrder.objects.select_related("quotation"), pk=order_id
    )
    if request.method == "POST":
        status = request.POST.get("status")
        description = request.POST.get("description", "").strip()
        if status in SalesOrder.Status.values and description:
            order.status = status
            order.save(update_fields=["status", "updated_at"])
            ShipmentEvent.objects.create(
                order=order,
                status=status,
                description=description,
                location=request.POST.get("location", "").strip(),
            )
            messages.success(request, "Shipment update recorded.")
            return redirect("preorders:operations-order", order_id)
        messages.error(request, "Select a valid status and enter an update description.")
    return render(
        request,
        "preorders/operations/order.html",
        {"order": order},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def credit_management(request):
    if request.method == "POST":
        customer, _ = CustomerCredit.objects.get_or_create(
            email=request.POST["email"].strip().lower(),
            defaults={"company_name": request.POST.get("company_name", "")},
        )
        customer.company_name = request.POST.get("company_name", customer.company_name)
        customer.credit_limit_qar = Decimal(request.POST.get("credit_limit_qar", "1000") or "1000")
        customer.allowed_terms = ",".join(request.POST.getlist("allowed_terms"))
        customer.is_approved = request.POST.get("is_approved") == "on"
        customer.save()
        messages.success(request, "Customer credit terms saved.")
        return redirect("preorders:operations-credit")
    return render(
        request,
        "preorders/operations/credit.html",
        {"customers": CustomerCredit.objects.all()},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def payment_management(request, invoice_id):
    invoice = get_object_or_404(Invoice.objects.select_related("quotation"), pk=invoice_id)
    if request.method == "POST":
        amount = Decimal(request.POST.get("amount_qar", "0"))
        if not 0 < amount <= invoice.balance_due_qar:
            messages.error(request, "Payment must not exceed the outstanding balance.")
        else:
            Payment.objects.create(
                invoice=invoice,
                method=request.POST.get("method", invoice.quotation.payment_terms),
                amount_qar=amount,
                transaction_reference=request.POST.get("transaction_reference", ""),
                receipt_number=request.POST.get("receipt_number", ""),
                paid_at=timezone.now(),
                status=Payment.Status.PAID,
                recorded_by=request.user,
                notes=request.POST.get("notes", ""),
            )
            invoice.balance_due_qar -= amount
            if invoice.balance_due_qar <= 0:
                invoice.status = Invoice.Status.PAID
            invoice.save(update_fields=["balance_due_qar", "status", "updated_at"])
            messages.success(request, "Payment recorded.")
            return redirect("preorders:operations-payment", invoice_id)
    return render(
        request,
        "preorders/operations/payment.html",
        {"invoice": invoice, "payment_choices": Quotation.PaymentTerms.choices},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def invoice_list(request):
    invoices = Invoice.objects.select_related("quotation__shipment").all()
    status = request.GET.get("status")
    if status in Invoice.Status.values:
        invoices = invoices.filter(status=status)
    if status == "outstanding":
        invoices = invoices.filter(balance_due_qar__gt=0).exclude(
            status=Invoice.Status.CANCELLED
        )
    if request.GET.get("scope") == "payments":
        invoices = invoices.filter(payments__status=Payment.Status.PAID).distinct()
    return render(
        request,
        "preorders/operations/invoices.html",
        {"invoices": invoices},
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def reports(request):
    product_totals = {}
    items = (
        SalesOrderItem.objects.exclude(order__status=SalesOrder.Status.CANCELLED)
        .select_related("product", "order__quotation__shipment")
    )
    for item in items:
        row = product_totals.setdefault(
            item.product.name,
            {"product": item.product.name, "quantity": Decimal("0"), "boxes": 0, "revenue": Decimal("0"), "cost": Decimal("0")},
        )
        row["quantity"] += item.actual_quantity_kg
        row["boxes"] += item.boxes
        row["revenue"] += item.line_total_qar
        row["cost"] += (
            item.actual_quantity_kg
            * item.product.purchase_price_usd_per_kg
            * item.order.quotation.shipment.usd_to_qar_rate
        )
    products = sorted(product_totals.values(), key=lambda row: row["revenue"], reverse=True)
    for row in products:
        row["margin"] = row["revenue"] - row["cost"]
    invoices = Invoice.objects.exclude(status=Invoice.Status.CANCELLED)
    totals = invoices.aggregate(total=Sum("total_qar"), outstanding=Sum("balance_due_qar"))
    return render(
        request,
        "preorders/operations/reports.html",
        {
            "products": products,
            "sales": totals["total"] or Decimal("0"),
            "outstanding": totals["outstanding"] or Decimal("0"),
            "paid": (totals["total"] or Decimal("0"))
            - (totals["outstanding"] or Decimal("0")),
        },
    )


@user_passes_test(staff_only, login_url=settings.DJANGO_ADMIN_LOGIN_URL)
def reports_audit_export(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="findpoint-preorder-audit-{timezone.localdate():%Y%m%d}.csv"'
    )
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(
        [
            "Record type",
            "Reference",
            "Customer",
            "Email",
            "Shipment",
            "Status",
            "Product",
            "Quantity kg",
            "Boxes",
            "Unit price QAR",
            "Line total QAR",
            "Invoice reference",
            "Invoice balance QAR",
            "Created at",
            "Reviewed by",
            "Audit detail",
        ]
    )
    quotations = (
        Quotation.objects.select_related(
            "shipment", "sales_order", "invoice", "closed_by"
        )
        .prefetch_related("lines__product", "sales_order__items", "invoice__payments")
        .order_by("-created_at")
    )
    for quotation in quotations:
        invoice = getattr(quotation, "invoice", None)
        reviewer = (
            quotation.closed_by.get_username()
            if quotation.closed_by
            else getattr(getattr(quotation, "sales_order", None), "confirmed_by", None)
        )
        for line in quotation.lines.all():
            writer.writerow(
                [
                    "Quotation line",
                    quotation.reference,
                    quotation.company_name,
                    quotation.customer_email,
                    quotation.shipment.code,
                    quotation.get_status_display(),
                    line.product.name,
                    line.actual_quantity_kg,
                    line.boxes,
                    line.unit_price_qar_per_kg,
                    line.line_total_qar,
                    invoice.reference if invoice else "",
                    invoice.balance_due_qar if invoice else "",
                    quotation.created_at.isoformat(),
                    reviewer.get_username() if hasattr(reviewer, "get_username") else "",
                    quotation.closure_reason,
                ]
            )
        for payment in invoice.payments.all() if invoice else ():
            writer.writerow(
                [
                    "Payment",
                    payment.transaction_reference or payment.receipt_number,
                    quotation.company_name,
                    quotation.customer_email,
                    quotation.shipment.code,
                    payment.get_status_display(),
                    "",
                    "",
                    "",
                    "",
                    payment.amount_qar,
                    invoice.reference,
                    invoice.balance_due_qar,
                    payment.created_at.isoformat(),
                    payment.recorded_by.get_username() if payment.recorded_by else "",
                    payment.notes,
                ]
            )
    return response

