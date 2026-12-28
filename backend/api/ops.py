import csv
import json
from decimal import Decimal
from urllib.parse import urlencode
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.conf import settings
from django.core.mail import send_mail
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from uuid import uuid4
from api.common import api_view, json_body, require_staff, validation_response
from api.ops_common import (
    create_instance,
    error_response,
    filter_by_search,
    get_object,
    paginated_response,
    parse_bool,
    reject_query_password,
    update_instance,
)
from apps.accounts.models import CustomerProfile
from apps.bookings.models import ConsultationAppointment, EventBooking
from apps.catalogue.models import Category, CustomerPrice, Product
from apps.enquiries.models import Enquiry, QuotationRequest, SupplierRegistration
from apps.orders.models import Order, TrackingEvent

User = get_user_model()


def user_summary(user):
    if not user:
        return None
    return {
        "id": user.pk,
        "username": user.username,
        "email": user.email,
        "full_name": user.get_full_name(),
    }


def enquiry_summary(enquiry):
    return {
        "id": enquiry.pk,
        "reference": enquiry.reference,
        "name": enquiry.name,
        "email": enquiry.email,
        "phone": enquiry.phone,
        "subject": enquiry.subject,
        "message": enquiry.message,
        "kind": enquiry.kind,
        "department": enquiry.department,
        "routed_to": enquiry.routed_to,
        "status": enquiry.status,
        "assigned_to": user_summary(enquiry.assigned_to),
        "assigned_staff_id": enquiry.assigned_to_id,
        "notes": enquiry.notes,
        "created_at": enquiry.created_at,
        "updated_at": enquiry.updated_at,
    }


def supplier_summary(registration):
    return {
        "id": registration.pk,
        "enquiry_id": registration.enquiry_id,
        "reference": registration.enquiry.reference,
        "company_name": registration.company_name,
        "registration_number": registration.registration_number,
        "product_categories": registration.product_categories,
        "website": registration.website,
        "address": registration.address,
        "contact_job_title": registration.contact_job_title,
        "country_of_supply": registration.country_of_supply,
        "tax_number": registration.tax_number,
        "years_in_business": registration.years_in_business,
        "minimum_order_value": registration.minimum_order_value,
        "lead_time_days": registration.lead_time_days,
        "monthly_capacity": registration.monthly_capacity,
        "certifications": registration.certifications,
        "quality_assurance": registration.quality_assurance,
        "payment_terms": registration.payment_terms,
        "requirements_accepted": registration.requirements_accepted,
        "document": registration.document.url if registration.document else None,
        "status": registration.enquiry.status,
        "contact": {
            "name": registration.enquiry.name,
            "email": registration.enquiry.email,
            "phone": registration.enquiry.phone,
        },
        "department": registration.enquiry.department,
        "assigned_to": user_summary(registration.enquiry.assigned_to),
        "notes": registration.enquiry.notes,
    }


def quotation_summary(quotation):
    return {
        "id": quotation.pk,
        "enquiry_id": quotation.enquiry_id,
        "reference": quotation.enquiry.reference,
        "company": quotation.company,
        "product_interest": quotation.product_interest,
        "quantity": quotation.quantity,
        "budget": quotation.budget,
        "needed_by": quotation.needed_by,
        "status": quotation.enquiry.status,
        "contact": {
            "name": quotation.enquiry.name,
            "email": quotation.enquiry.email,
            "phone": quotation.enquiry.phone,
        },
    }


def profile_summary(profile):
    return {
        "id": profile.pk,
        "user": user_summary(profile.user),
        "account_type": profile.account_type,
        "company": profile.company,
        "phone": profile.phone,
        "address": profile.address,
        "is_approved_wholesale": profile.is_approved_wholesale,
        "approval_status": profile.approval_status,
        "rejection_reason": profile.rejection_reason,
        "reviewed_by": user_summary(profile.reviewed_by),
        "reviewed_at": profile.reviewed_at,
        "created_at": profile.created_at,
        "updated_at": profile.updated_at,
    }


def category_summary(category):
    return {
        "id": category.pk,
        "name": category.name,
        "slug": category.slug,
        "description": category.description,
        "is_active": category.is_active,
        "product_count": getattr(category, "product_count", category.products.count()),
        "created_at": category.created_at,
        "updated_at": category.updated_at,
    }


def product_summary(product):
    return {
        "id": product.pk,
        "category": {"id": product.category_id, "name": product.category.name, "slug": product.category.slug},
        "sku": product.sku,
        "name": product.name,
        "name_ar": product.name_ar,
        "slug": product.slug,
        "description": product.description,
        "description_ar": product.description_ar,
        "image_url": product.image.url if product.image else product.image_url,
        "base_price": product.base_price,
        "unit": product.unit,
        "minimum_order_quantity": product.minimum_order_quantity,
        "is_wholesale": product.is_wholesale,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
    }


def price_summary(price):
    return {
        "id": price.pk,
        "user": user_summary(price.user),
        "product": {
            "id": price.product_id,
            "sku": price.product.sku,
            "name": price.product.name,
            "slug": price.product.slug,
        },
        "price": price.price,
        "minimum_quantity": price.minimum_quantity,
        "valid_from": price.valid_from,
        "valid_until": price.valid_until,
        "is_active": price.is_active,
        "created_at": price.created_at,
        "updated_at": price.updated_at,
    }


def event_summary(event):
    return {
        "id": event.pk,
        "reference": event.reference,
        "name": event.name,
        "email": event.email,
        "phone": event.phone,
        "notes": event.notes,
        "event_name": event.event_name,
        "event_date": event.event_date,
        "location": event.location,
        "guest_count": event.guest_count,
        "event_type": event.event_type,
        "status": event.status,
        "created_at": event.created_at,
        "updated_at": event.updated_at,
    }


def consultation_summary(appointment):
    return {
        "id": appointment.pk,
        "reference": appointment.reference,
        "name": appointment.name,
        "email": appointment.email,
        "phone": appointment.phone,
        "notes": appointment.notes,
        "starts_at": appointment.starts_at,
        "duration_minutes": appointment.duration_minutes,
        "topic": appointment.topic,
        "status": appointment.status,
        "created_at": appointment.created_at,
        "updated_at": appointment.updated_at,
    }


def tracking_summary(event):
    return {
        "id": event.pk,
        "order_id": event.order_id,
        "status": event.status,
        "description": event.description,
        "location": event.location,
        "occurred_at": event.occurred_at,
        "created_at": event.created_at,
    }


def order_summary(order):
    total = sum((item.line_total for item in order.items.all()), Decimal("0.00"))
    return {
        "id": order.pk,
        "reference": order.reference,
        "customer": user_summary(order.customer),
        "status": order.status,
        "currency": order.currency,
        "delivery_address": order.delivery_address,
        "tracking_reference": order.tracking_reference,
        "placed_at": order.placed_at,
        "updated_at": order.updated_at,
        "total": total,
        "items": [
            {
                "id": item.pk,
                "product_id": item.product_id,
                "sku": item.product.sku,
                "name": item.product.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            }
            for item in order.items.all()
        ],
        "tracking_events": [tracking_summary(event) for event in order.tracking_events.all()],
    }


def operation_notifications(limit):
    items = []
    for enquiry in Enquiry.objects.exclude(status=Enquiry.Status.CLOSED).order_by("-created_at")[:limit]:
        items.append(
            {
                "id": f"enquiry-{enquiry.pk}",
                "type": "enquiry",
                "title": enquiry.subject,
                "reference": enquiry.reference,
                "message": f"{enquiry.reference} - {enquiry.get_status_display()}",
                "url": f"/enquiries/{enquiry.pk}",
                "created_at": enquiry.created_at,
                "unread": enquiry.status == Enquiry.Status.NEW,
            }
        )
    for profile in CustomerProfile.objects.filter(
        approval_status=CustomerProfile.ApprovalStatus.PENDING
    ).select_related("user").order_by("-created_at")[:limit]:
        items.append(
            {
                "id": f"customer-{profile.pk}",
                "type": "customer_approval",
                "title": profile.company or profile.user.get_full_name() or profile.user.username,
                "message": "Customer account is awaiting review.",
                "url": f"/customers/{profile.pk}",
                "created_at": profile.created_at,
                "unread": True,
            }
        )
    for registration in SupplierRegistration.objects.select_related("enquiry").exclude(
        enquiry__status=Enquiry.Status.CLOSED
    ).order_by("-enquiry__created_at")[:limit]:
        items.append(
            {
                "id": f"supplier-{registration.pk}",
                "type": "supplier",
                "title": registration.company_name,
                "message": f"Supplier registration - {registration.enquiry.get_status_display()}",
                "url": f"/suppliers/{registration.pk}",
                "created_at": registration.enquiry.created_at,
                "unread": registration.enquiry.status == Enquiry.Status.NEW,
            }
        )
    for booking in EventBooking.objects.filter(status=EventBooking.Status.REQUESTED).order_by(
        "-created_at"
    )[:limit]:
        items.append(
            {
                "id": f"event-{booking.pk}",
                "type": "booking",
                "title": booking.event_name,
                "message": f"Event booking for {booking.event_date}",
                "url": f"/events/{booking.pk}",
                "created_at": booking.created_at,
                "unread": True,
            }
        )
    for appointment in ConsultationAppointment.objects.filter(
        status=ConsultationAppointment.Status.REQUESTED
    ).order_by("-created_at")[:limit]:
        items.append(
            {
                "id": f"consultation-{appointment.pk}",
                "type": "booking",
                "title": appointment.topic,
                "message": f"Consultation requested for {appointment.starts_at}",
                "url": f"/consultations/{appointment.pk}",
                "created_at": appointment.created_at,
                "unread": True,
            }
        )
    items.sort(key=lambda item: item["created_at"], reverse=True)
    return items[:limit]


def require_object(data):
    if not isinstance(data, dict):
        raise ValidationError("A JSON object is required.")
    return data


@csrf_exempt
@api_view("POST")
def staff_login(request):
    rejection = reject_query_password(request)
    if rejection:
        return rejection
    try:
        data = require_object(json_body(request))
        identifier = str(data.get("username", data.get("email", ""))).strip()
        password = data.get("password", "")
        if not identifier or not isinstance(password, str) or not password:
            raise ValidationError({"non_field_errors": ["username (or email) and password are required."]})
        username = identifier
        if "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                username = matched.get_username()
        user = authenticate(request, username=username, password=password)
        if user is None:
            return JsonResponse({"detail": "Invalid credentials."}, status=401)
        if not (user.is_staff or user.is_superuser):
            return JsonResponse({"detail": "Staff access required."}, status=403)
        login(request, user)
        csrf_token = get_token(request)
        return JsonResponse(
            {
                "authenticated": True,
                "csrf_token": csrf_token,
                "user": {
                    **user_summary(user),
                    "is_staff": user.is_staff,
                    "is_superuser": user.is_superuser,
                },
            }
        )
    except (ValidationError, TypeError) as error:
        return validation_response(error if isinstance(error, ValidationError) else ValidationError(str(error)))


@csrf_exempt
@api_view("POST")
def staff_register(request):
    try:
        data = require_object(json_body(request))
        allowed = {"username", "email", "first_name", "last_name", "password"}
        unknown = set(data) - allowed
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        username = str(data.get("username", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = data.get("password", "")
        if not username or not email or not isinstance(password, str) or not password:
            raise ValidationError({
                "non_field_errors": ["Username, company email and password are required."]
            })
        if not email.endswith("@findpointco.com"):
            raise ValidationError({
                "email": ["Use your approved @findpointco.com staff email address."]
            })
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError({"username": ["This username is already in use."]})
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({"email": ["This email address is already registered."]})
        user = User(
            username=username,
            email=email,
            first_name=str(data.get("first_name", "")).strip(),
            last_name=str(data.get("last_name", "")).strip(),
            is_staff=True,
            is_active=False,
        )
        validate_password(password, user)
        user.set_password(password)
        user.full_clean()
        user.save()
        return JsonResponse(
            {
                "detail": "Your staff account request was submitted. An administrator must approve it before you can sign in.",
                "approval_status": "pending",
            },
            status=201,
        )
    except ValidationError as error:
        return validation_response(error)


@api_view("GET", "POST")
@require_staff
def staff_accounts(request):
    if not request.user.is_superuser:
        return JsonResponse({"detail": "Administrator access required."}, status=403)
    if request.method == "GET":
        users = User.objects.filter(is_staff=True).order_by("username")
        return JsonResponse({"results": [
            {**user_summary(user), "is_superuser": user.is_superuser, "is_active": user.is_active}
            for user in users
        ]})
    try:
        data = require_object(json_body(request))
        allowed = {"username", "email", "first_name", "last_name", "password"}
        unknown = set(data) - allowed
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        username = str(data.get("username", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = data.get("password", "")
        if not username or not email or not isinstance(password, str) or not password:
            raise ValidationError({
                "non_field_errors": ["Username, email and password are required."]
            })
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError({"username": ["This username is already in use."]})
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({"email": ["This email address is already in use."]})
        user = User(
            username=username,
            email=email,
            first_name=str(data.get("first_name", "")).strip(),
            last_name=str(data.get("last_name", "")).strip(),
            is_staff=True,
            is_active=True,
        )
        validate_password(password, user)
        user.set_password(password)
        user.full_clean()
        user.save()
        return JsonResponse({**user_summary(user), "is_staff": True}, status=201)
    except ValidationError as error:
        return validation_response(error)


@api_view("POST")
@require_staff
def approve_staff_account(request, pk):
    if not request.user.is_superuser:
        return JsonResponse({"detail": "Administrator access required."}, status=403)
    user = get_object(User, pk)
    if user is None or not user.is_staff:
        return JsonResponse({"detail": "Staff account not found."}, status=404)
    if user.is_active:
        return JsonResponse({"detail": "This staff account is already active."}, status=400)
    if not user.email.lower().endswith("@findpointco.com"):
        return JsonResponse(
            {"detail": "Only @findpointco.com staff accounts can be approved."},
            status=400,
        )
    user.is_active = True
    user.save(update_fields=["is_active"])
    return JsonResponse({**user_summary(user), "is_active": True, "is_staff": True})


@api_view("POST")
@require_staff
def staff_logout(request):
    logout(request)
    return JsonResponse({"authenticated": False})


@api_view("GET")
@require_staff
def staff_me(request):
    get_token(request)
    return JsonResponse(
        {
            "authenticated": True,
            "user": {
                **user_summary(request.user),
                "is_staff": request.user.is_staff,
                "is_superuser": request.user.is_superuser,
            },
        }
    )


@api_view("POST")
@require_staff
def staff_change_password(request):
    try:
        data = require_object(json_body(request))
        unknown = set(data) - {"current_password", "new_password"}
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        current_password = data.get("current_password", "")
        new_password = data.get("new_password", "")
        if not request.user.check_password(current_password):
            raise ValidationError({"current_password": ["The current password is incorrect."]})
        validate_password(new_password, request.user)
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return JsonResponse({"detail": "Password changed successfully."})
    except ValidationError as error:
        return validation_response(error)


@csrf_exempt
@api_view("POST")
def staff_password_reset_request(request):
    try:
        data = require_object(json_body(request))
        unknown = set(data) - {"email"}
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        email = str(data.get("email", "")).strip()
        if not email:
            raise ValidationError({"email": ["Email is required."]})
        user = User.objects.filter(
            email__iexact=email, is_active=True, is_staff=True
        ).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            separator = "&" if "?" in settings.STAFF_PASSWORD_RESET_URL else "?"
            reset_url = (
                f"{settings.STAFF_PASSWORD_RESET_URL}{separator}"
                f"{urlencode({'uid': uid, 'token': token})}"
            )
            send_mail(
                "Reset your FindPoint Operations password",
                (
                    f"Hello {user.get_full_name() or user.username},\n\n"
                    "Use this one-time link to choose a new operations password:\n\n"
                    f"{reset_url}\n\n"
                    "This link expires in one hour. If you did not request it, "
                    "no action is required.\n"
                ),
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False,
            )
        return JsonResponse({
            "detail": "If an active staff account matches that email, a reset link has been sent."
        })
    except ValidationError as error:
        return validation_response(error)


@csrf_exempt
@api_view("POST")
def staff_password_reset_confirm(request):
    try:
        data = require_object(json_body(request))
        unknown = set(data) - {"uid", "token", "new_password"}
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        uid = str(data.get("uid", ""))
        token = str(data.get("token", ""))
        password = data.get("new_password", "")
        if not uid or not token or not isinstance(password, str) or not password:
            raise ValidationError({
                "non_field_errors": ["A valid reset link and new password are required."]
            })
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            raise ValidationError({"non_field_errors": ["This reset link is invalid or expired."]})
        if not (
            user.is_active
            and user.is_staff
            and default_token_generator.check_token(user, token)
        ):
            raise ValidationError({"non_field_errors": ["This reset link is invalid or expired."]})
        validate_password(password, user)
        user.set_password(password)
        user.save(update_fields=["password"])
        return JsonResponse({"detail": "Password reset successfully. You can now sign in."})
    except ValidationError as error:
        return validation_response(error)


@api_view("GET")
@require_staff
def dashboard(request):
    today = timezone.localdate()
    counts = {
        "customers": CustomerProfile.objects.count(),
        "customers_pending_approval": CustomerProfile.objects.filter(
            approval_status=CustomerProfile.ApprovalStatus.PENDING
        ).count(),
        "enquiries": Enquiry.objects.count(),
        "open_enquiries": Enquiry.objects.exclude(status=Enquiry.Status.CLOSED).count(),
        "supplier_registrations": SupplierRegistration.objects.count(),
        "events": EventBooking.objects.count(),
        "upcoming_events": EventBooking.objects.filter(event_date__gte=today).exclude(
            status=EventBooking.Status.CANCELLED
        ).count(),
        "consultations": ConsultationAppointment.objects.count(),
        "upcoming_consultations": ConsultationAppointment.objects.filter(
            starts_at__gte=timezone.now()
        ).exclude(status=ConsultationAppointment.Status.CANCELLED).count(),
        "orders": Order.objects.count(),
        "open_orders": Order.objects.exclude(
            status__in=(Order.Status.DELIVERED, Order.Status.CANCELLED)
        ).count(),
        "products": Product.objects.count(),
        "active_products": Product.objects.filter(is_active=True).count(),
    }
    return JsonResponse(
        {
            "counts": counts,
            "notifications": operation_notifications(6),
            "generated_at": timezone.now(),
        }
    )


@api_view("GET")
@require_staff
def notifications(request):
    items = operation_notifications(20)
    return JsonResponse({"count": len(items), "results": items})


@api_view("GET")
@require_staff
def enquiry_list(request):
    queryset = Enquiry.objects.select_related("assigned_to")
    queryset = filter_by_search(queryset, request.GET.get("q"), ["reference", "name", "email", "subject"])
    for key in ("status", "kind", "department", "assigned_to_id"):
        value = request.GET.get(key)
        if value:
            queryset = queryset.filter(**{key: value})
    return paginated_response(request, queryset, enquiry_summary)


@api_view("GET", "PATCH", "PUT")
@require_staff
def enquiry_detail(request, pk):
    enquiry = get_object(Enquiry, pk, Enquiry.objects.select_related("assigned_to"))
    if enquiry is None:
        return JsonResponse({"detail": "Enquiry not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(enquiry_summary(enquiry))
    try:
        data = require_object(json_body(request))
        allowed = {"status", "department", "assigned_to_id", "assigned_staff_id", "notes", "routed_to"}
        unknown = set(data) - allowed
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        if "assigned_staff_id" in data:
            if "assigned_to_id" in data and data["assigned_to_id"] != data["assigned_staff_id"]:
                raise ValidationError({"assigned_staff_id": ["Conflicts with assigned_to_id."]})
            data["assigned_to_id"] = data.pop("assigned_staff_id")
        changed = []
        for field, value in data.items():
            if field == "assigned_to_id":
                assignee = None if value in (None, "") else get_object(User, value)
                if value not in (None, "") and (assignee is None or not assignee.is_staff):
                    raise ValidationError({"assigned_to_id": ["Select an active staff user."]})
                enquiry.assigned_to = assignee
            else:
                setattr(enquiry, field, value)
            changed.append(field)
        if not changed:
            raise ValidationError({"non_field_errors": ["At least one field is required."]})
        enquiry.clean_fields(exclude=[f.name for f in enquiry._meta.fields if f.name != "assigned_to" and f.name not in changed])
        enquiry.save()
        return JsonResponse(enquiry_summary(enquiry))
    except ValidationError as error:
        return validation_response(error)


@api_view("GET")
@require_staff
def supplier_list(request):
    queryset = SupplierRegistration.objects.select_related("enquiry", "enquiry__assigned_to")
    queryset = filter_by_search(
        queryset, request.GET.get("q"), ["company_name", "registration_number", "enquiry__reference"]
    )
    if request.GET.get("status"):
        queryset = queryset.filter(enquiry__status=request.GET["status"])
    return paginated_response(request, queryset, supplier_summary)


@api_view("GET", "PATCH", "PUT")
@require_staff
def supplier_detail(request, pk):
    registration = get_object(
        SupplierRegistration,
        pk,
        SupplierRegistration.objects.select_related("enquiry", "enquiry__assigned_to"),
    )
    if registration is None:
        return JsonResponse({"detail": "Supplier registration not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(supplier_summary(registration))
    try:
        data = require_object(json_body(request))
        enquiry_fields = {key: data.pop(key) for key in list(data) if key in ("status", "department", "notes")}
        registration_fields = {
            key: data[key]
            for key in data
            if key
            in (
                "company_name", "registration_number", "product_categories",
                "website", "address", "contact_job_title", "country_of_supply",
                "tax_number", "years_in_business", "minimum_order_value",
                "lead_time_days", "monthly_capacity", "certifications",
                "quality_assurance", "payment_terms", "requirements_accepted",
            )
        }
        unknown = set(data) - set(registration_fields)
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        with transaction.atomic():
            for key, value in registration_fields.items():
                setattr(registration, key, value)
            if registration_fields:
                registration.full_clean()
                registration.save(update_fields=list(registration_fields))
            for key, value in enquiry_fields.items():
                setattr(registration.enquiry, key, value)
            if enquiry_fields:
                registration.enquiry.full_clean(exclude=["message", "phone"])
                registration.enquiry.save(update_fields=list(enquiry_fields) + ["updated_at"])
        if not registration_fields and not enquiry_fields:
            raise ValidationError({"non_field_errors": ["At least one field is required."]})
        return JsonResponse(supplier_summary(registration))
    except ValidationError as error:
        return validation_response(error)


@api_view("GET")
@require_staff
def quotation_list(request):
    queryset = QuotationRequest.objects.select_related("enquiry")
    queryset = filter_by_search(
        queryset, request.GET.get("q"), ["enquiry__reference", "company", "product_interest"]
    )
    if request.GET.get("status"):
        queryset = queryset.filter(enquiry__status=request.GET["status"])
    return paginated_response(request, queryset, quotation_summary)


@api_view("GET", "PATCH", "PUT")
@require_staff
def quotation_detail(request, pk):
    quotation = get_object(QuotationRequest, pk, QuotationRequest.objects.select_related("enquiry"))
    if quotation is None:
        return JsonResponse({"detail": "Quotation request not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(quotation_summary(quotation))
    try:
        data = require_object(json_body(request))
        if set(data) != {"status"}:
            raise ValidationError({"status": ["Only status can be updated here."]})
        quotation.enquiry.status = data["status"]
        quotation.enquiry.clean_fields(exclude=[f.name for f in quotation.enquiry._meta.fields if f.name != "status"])
        quotation.enquiry.save(update_fields=["status", "updated_at"])
        return JsonResponse(quotation_summary(quotation))
    except ValidationError as error:
        return validation_response(error)


@api_view("GET")
@require_staff
def customer_list(request):
    queryset = CustomerProfile.objects.select_related("user", "reviewed_by").order_by("-created_at", "pk")
    queryset = filter_by_search(queryset, request.GET.get("q"), ["user__username", "user__email", "company"])
    for field in ("account_type", "approval_status"):
        if request.GET.get(field):
            queryset = queryset.filter(**{field: request.GET[field]})
    if "approved" in request.GET:
        try:
            queryset = queryset.filter(is_approved_wholesale=parse_bool(request.GET["approved"]))
        except ValidationError as error:
            return validation_response(error)
    return paginated_response(request, queryset, profile_summary)


@api_view("GET", "PATCH", "PUT")
@require_staff
def customer_detail(request, pk):
    profile = get_object(CustomerProfile, pk, CustomerProfile.objects.select_related("user", "reviewed_by"))
    if profile is None:
        return JsonResponse({"detail": "Customer profile not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(profile_summary(profile))
    try:
        profile, _ = update_instance(
            request,
            profile,
            ("account_type", "company", "phone", "address", "is_approved_wholesale", "approval_status", "rejection_reason"),
        )
        if profile.approval_status == CustomerProfile.ApprovalStatus.APPROVED:
            profile.is_approved_wholesale = profile.account_type == CustomerProfile.AccountType.WHOLESALE
        else:
            profile.is_approved_wholesale = False
        profile.reviewed_by = request.user
        profile.reviewed_at = timezone.now()
        profile.save(update_fields=["is_approved_wholesale", "reviewed_by", "reviewed_at", "updated_at"])
        return JsonResponse(profile_summary(profile))
    except (ValidationError, TypeError) as error:
        return error_response(error)


@api_view("POST")
@require_staff
def approve_customer(request, pk):
    return _review_customer(request, pk, CustomerProfile.ApprovalStatus.APPROVED)


@api_view("POST")
@require_staff
def reject_customer(request, pk):
    return _review_customer(request, pk, CustomerProfile.ApprovalStatus.REJECTED)


def _review_customer(request, pk, status):
    profile = get_object(CustomerProfile, pk, CustomerProfile.objects.select_related("user"))
    if profile is None:
        return JsonResponse({"detail": "Customer profile not found."}, status=404)
    try:
        data = require_object(json_body(request)) if request.content_type == "application/json" else {}
        unknown = set(data) - {"rejection_reason", "notes"}
        if unknown:
            raise ValidationError({key: ["Unknown field."] for key in unknown})
        profile.approval_status = status
        profile.rejection_reason = data.get("rejection_reason", data.get("notes", ""))
        if status == CustomerProfile.ApprovalStatus.APPROVED:
            profile.rejection_reason = ""
            profile.is_approved_wholesale = (
                profile.account_type == CustomerProfile.AccountType.WHOLESALE
            )
        else:
            if profile.account_type == CustomerProfile.AccountType.WHOLESALE and not profile.rejection_reason:
                raise ValidationError({"rejection_reason": ["A reason is required when rejecting a wholesale account."]})
            profile.is_approved_wholesale = False
        profile.reviewed_by = request.user
        profile.reviewed_at = timezone.now()
        profile.save(
            update_fields=[
                "approval_status",
                "rejection_reason",
                "is_approved_wholesale",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )
        return JsonResponse(profile_summary(profile))
    except ValidationError as error:
        return validation_response(error)


@api_view("GET", "POST")
@require_staff
def category_list(request):
    queryset = Category.objects.annotate(product_count=Count("products"))
    if request.method == "GET":
        queryset = filter_by_search(queryset, request.GET.get("q"), ["name", "slug"])
        if "is_active" in request.GET:
            try:
                queryset = queryset.filter(is_active=parse_bool(request.GET["is_active"]))
            except ValidationError as error:
                return validation_response(error)
        return paginated_response(request, queryset, category_summary)
    try:
        data = require_object(json_body(request))
        data.setdefault("slug", slugify(str(data.get("name", ""))))
        category = create_instance(Category, data, ("name", "slug", "description", "is_active"))
        return JsonResponse(category_summary(category), status=201)
    except (ValidationError, TypeError) as error:
        return error_response(error)


@api_view("GET", "PATCH", "PUT", "DELETE")
@require_staff
def category_detail(request, pk):
    category = get_object(Category, pk, Category.objects.annotate(product_count=Count("products")))
    if category is None:
        return JsonResponse({"detail": "Category not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(category_summary(category))
    if request.method == "DELETE":
        if category.products.exists():
            return JsonResponse(
                {"detail": "Categories containing products cannot be deleted."}, status=409
            )
        category.delete()
        return JsonResponse({}, status=200)
    try:
        category, _ = update_instance(
            request, category, ("name", "slug", "description", "is_active")
        )
        return JsonResponse(category_summary(category))
    except (ValidationError, TypeError) as error:
        return error_response(error)


@api_view("GET", "POST")
@require_staff
def product_list(request):
    queryset = Product.objects.select_related("category")
    if request.method == "GET":
        queryset = filter_by_search(queryset, request.GET.get("q"), ["name", "sku", "slug"])
        if request.GET.get("category"):
            try:
                queryset = queryset.filter(category_id=int(request.GET["category"]))
            except ValueError:
                queryset = queryset.filter(category__slug=request.GET["category"])
        for field in ("is_active", "is_wholesale"):
            if field in request.GET:
                try:
                    queryset = queryset.filter(**{field: parse_bool(request.GET[field])})
                except ValidationError as error:
                    return validation_response(error)
        return paginated_response(request, queryset, product_summary)
    try:
        data = require_object(json_body(request))
        if "category_id" not in data and "category" in data:
            data["category_id"] = data.pop("category")
        data.setdefault("slug", slugify(str(data.get("name", ""))))
        if not str(data.get("sku", "")).strip():
            category = Category.objects.filter(pk=data.get("category_id")).first()
            prefix = "".join(part[:2] for part in (category.slug if category else "product").split("-")).upper()
            data["sku"] = f"FP-{prefix}-{uuid4().hex[:6].upper()}"
        product = create_instance(
            Product,
            data,
            (
                "category_id", "sku", "name", "name_ar", "slug", "description",
                "description_ar", "image_url", "base_price", "unit",
                "minimum_order_quantity", "is_wholesale", "is_active",
            ),
        )
        return JsonResponse(product_summary(product), status=201)
    except (ValidationError, TypeError, ValueError) as error:
        return error_response(error)


@api_view("GET", "PATCH", "PUT", "DELETE")
@require_staff
def product_detail(request, pk):
    product = get_object(Product, pk, Product.objects.select_related("category"))
    if product is None:
        return JsonResponse({"detail": "Product not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(product_summary(product))
    if request.method == "DELETE":
        try:
            product.delete()
        except Exception:
            return JsonResponse({"detail": "Product cannot be deleted while referenced by orders."}, status=409)
        return JsonResponse({}, status=200)
    try:
        product, _ = update_instance(
            request,
            product,
            (
                "category_id", "sku", "name", "name_ar", "slug", "description",
                "description_ar", "image_url", "base_price", "unit",
                "minimum_order_quantity", "is_wholesale", "is_active",
            ),
            {"category": "category_id"},
        )
        return JsonResponse(product_summary(product))
    except (ValidationError, TypeError, ValueError) as error:
        return error_response(error)


@api_view("POST")
@require_staff
def product_image_upload(request, pk):
    product = get_object(Product, pk)
    if product is None:
        return JsonResponse({"detail": "Product not found."}, status=404)
    image = request.FILES.get("image")
    if image is None:
        return JsonResponse({"detail": "Select an image to upload."}, status=400)
    if image.size > 8 * 1024 * 1024:
        return JsonResponse({"detail": "The product image must be 8 MB or smaller."}, status=400)
    product.image = image
    try:
        product.full_clean(exclude=[field.name for field in product._meta.fields if field.name != "image"])
        product.save(update_fields=["image", "updated_at"])
    except ValidationError as error:
        return validation_response(error)
    return JsonResponse(product_summary(product))


@api_view("GET")
@require_staff
def audit_export(request):
    exporters = {
        "enquiries": (
            Enquiry.objects.select_related("assigned_to"),
            enquiry_summary,
        ),
        "customers": (
            CustomerProfile.objects.select_related("user", "reviewed_by"),
            profile_summary,
        ),
        "suppliers": (
            SupplierRegistration.objects.select_related("enquiry", "enquiry__assigned_to"),
            supplier_summary,
        ),
        "products": (Product.objects.select_related("category"), product_summary),
        "orders": (
            Order.objects.select_related("customer").prefetch_related(
                "items__product", "tracking_events"
            ),
            order_summary,
        ),
        "pricing": (
            CustomerPrice.objects.select_related("user", "product"),
            price_summary,
        ),
    }
    section = request.GET.get("section", "enquiries")
    if section not in exporters:
        return JsonResponse({"detail": "Select a valid audit section."}, status=400)
    queryset, serializer = exporters[section]
    query = request.GET.get("q")
    search_fields = {
        "enquiries": ["reference", "name", "email", "subject"],
        "customers": ["user__username", "user__email", "company"],
        "suppliers": ["company_name", "registration_number", "enquiry__reference"],
        "products": ["name", "sku", "slug"],
        "orders": ["reference", "customer__username", "customer__email"],
        "pricing": ["user__username", "user__email", "product__name", "product__sku"],
    }
    queryset = filter_by_search(queryset, query, search_fields[section])
    records = [serializer(item) for item in queryset]
    columns = sorted({key for record in records for key in record})
    if not columns:
        columns = ["id"]
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="findpoint-{section}-audit-{timezone.localdate():%Y%m%d}.csv"'
    )
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(columns)
    for record in records:
        writer.writerow(
            [
                json.dumps(record.get(column), default=str, ensure_ascii=False)
                if isinstance(record.get(column), (dict, list))
                else record.get(column, "")
                for column in columns
            ]
        )
    return response


def booking_list(request, model, serializer, search_fields):
    queryset = model.objects.all()
    queryset = filter_by_search(queryset, request.GET.get("q"), search_fields)
    if request.GET.get("status"):
        queryset = queryset.filter(status=request.GET["status"])
    return paginated_response(request, queryset, serializer)


def booking_detail(request, pk, model, serializer, label):
    booking = get_object(model, pk)
    if booking is None:
        return JsonResponse({"detail": f"{label} not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(serializer(booking))
    try:
        data = require_object(json_body(request))
        if set(data) - {"status"}:
            raise ValidationError({"status": ["Only status can be updated."]})
        if "status" not in data:
            raise ValidationError({"status": ["This field is required."]})
        booking.status = data["status"]
        booking.clean_fields(exclude=[f.name for f in booking._meta.fields if f.name != "status"])
        booking.save(update_fields=["status", "updated_at"])
        return JsonResponse(serializer(booking))
    except ValidationError as error:
        return validation_response(error)


@api_view("GET")
@require_staff
def event_list(request):
    return booking_list(request, EventBooking, event_summary, ["reference", "name", "email", "event_name"])


@api_view("GET", "PATCH", "PUT")
@require_staff
def event_detail(request, pk):
    return booking_detail(request, pk, EventBooking, event_summary, "Event booking")


@api_view("GET")
@require_staff
def consultation_list(request):
    return booking_list(
        request, ConsultationAppointment, consultation_summary, ["reference", "name", "email", "topic"]
    )


@api_view("GET", "PATCH", "PUT")
@require_staff
def consultation_detail(request, pk):
    return booking_detail(
        request, pk, ConsultationAppointment, consultation_summary, "Consultation appointment"
    )


@api_view("GET")
@require_staff
def order_list(request):
    queryset = Order.objects.select_related("customer").prefetch_related(
        "items__product", "tracking_events"
    )
    queryset = filter_by_search(
        queryset, request.GET.get("q"), ["reference", "customer__username", "customer__email", "tracking_reference"]
    )
    if request.GET.get("status"):
        queryset = queryset.filter(status=request.GET["status"])
    return paginated_response(request, queryset, order_summary)


@api_view("GET", "PATCH", "PUT")
@require_staff
def order_detail(request, pk):
    order = get_object(
        Order,
        pk,
        Order.objects.select_related("customer").prefetch_related("items__product", "tracking_events"),
    )
    if order is None:
        return JsonResponse({"detail": "Order not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(order_summary(order))
    try:
        order, _ = update_instance(
            request, order, ("status", "tracking_reference", "delivery_address")
        )
        return JsonResponse(order_summary(order))
    except (ValidationError, TypeError) as error:
        return error_response(error)


@api_view("GET", "POST")
@require_staff
def tracking_event_list(request, order_id):
    order = get_object(Order, order_id)
    if order is None:
        return JsonResponse({"detail": "Order not found."}, status=404)
    if request.method == "GET":
        return paginated_response(
            request, order.tracking_events.all(), tracking_summary
        )
    try:
        data = require_object(json_body(request))
        event = create_instance(
            TrackingEvent,
            data,
            ("status", "description", "location", "occurred_at"),
            {"order": order},
        )
        return JsonResponse(tracking_summary(event), status=201)
    except (ValidationError, TypeError, ValueError) as error:
        return error_response(error)


@api_view("GET", "PATCH", "PUT", "DELETE")
@require_staff
def tracking_event_detail(request, pk):
    event = get_object(TrackingEvent, pk)
    if event is None:
        return JsonResponse({"detail": "Tracking event not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(tracking_summary(event))
    if request.method == "DELETE":
        event.delete()
        return JsonResponse({})
    try:
        event, _ = update_instance(
            request, event, ("status", "description", "location", "occurred_at")
        )
        return JsonResponse(tracking_summary(event))
    except (ValidationError, TypeError, ValueError) as error:
        return error_response(error)


@api_view("GET", "POST")
@require_staff
def customer_price_list(request):
    queryset = CustomerPrice.objects.select_related("user", "product")
    if request.GET.get("user_id"):
        queryset = queryset.filter(user_id=request.GET["user_id"])
    if request.GET.get("product_id"):
        queryset = queryset.filter(product_id=request.GET["product_id"])
    if "is_active" in request.GET:
        try:
            queryset = queryset.filter(is_active=parse_bool(request.GET["is_active"]))
        except ValidationError as error:
            return validation_response(error)
    if request.method == "GET":
        return paginated_response(request, queryset, price_summary)
    try:
        data = require_object(json_body(request))
        if "user" in data and "user_id" not in data:
            data["user_id"] = data.pop("user")
        if "product" in data and "product_id" not in data:
            data["product_id"] = data.pop("product")
        price = create_instance(
            CustomerPrice,
            data,
            (
                "user_id", "product_id", "price", "minimum_quantity",
                "valid_from", "valid_until", "is_active",
            ),
        )
        return JsonResponse(price_summary(price), status=201)
    except (ValidationError, TypeError, ValueError) as error:
        return error_response(error)


@api_view("GET", "PATCH", "PUT", "DELETE")
@require_staff
def customer_price_detail(request, pk):
    price = get_object(CustomerPrice, pk, CustomerPrice.objects.select_related("user", "product"))
    if price is None:
        return JsonResponse({"detail": "Customer price not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(price_summary(price))
    if request.method == "DELETE":
        price.delete()
        return JsonResponse({})
    try:
        price, _ = update_instance(
            request,
            price,
            (
                "user_id", "product_id", "price", "minimum_quantity",
                "valid_from", "valid_until", "is_active",
            ),
            {"user": "user_id", "product": "product_id"},
        )
        return JsonResponse(price_summary(price))
    except (ValidationError, TypeError, ValueError) as error:
        return error_response(error)
