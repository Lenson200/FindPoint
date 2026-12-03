from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from api.common import api_view, json_body, validation_response

from .models import Enquiry, QuotationRequest, SupplierRegistration
from .routing import route_enquiry

CONTACT_FIELDS = ("name", "email", "phone", "subject", "message", "kind")


def make_enquiry(data, forced_kind=None):
    enquiry = Enquiry(**{key: data.get(key, "") for key in CONTACT_FIELDS})
    if forced_kind:
        enquiry.kind = forced_kind
    enquiry.full_clean()
    enquiry.routed_to = route_enquiry(enquiry.kind)
    enquiry.status = Enquiry.Status.ROUTED
    enquiry.save()
    return enquiry


@csrf_exempt
@api_view("POST")
def web_enquiry(request):
    """Accept the public website's unified form and route it to the right team."""
    try:
        data = json_body(request)
        enquiry_type = data.get("enquiry_type", "general")
        type_labels = {
            "general": ("General business enquiry", Enquiry.Kind.GENERAL),
            "quotation": ("Business quotation", Enquiry.Kind.SALES),
            "supplier": ("Supplier registration", Enquiry.Kind.WHOLESALE),
            "event": ("Venue or event enquiry", Enquiry.Kind.SALES),
            "consultation": ("Management consultation", Enquiry.Kind.GENERAL),
            "knowcents": ("Knowcents early access", Enquiry.Kind.SUPPORT),
        }
        subject, kind = type_labels.get(enquiry_type, type_labels["general"])
        normalized = {
            "name": data.get("full_name", data.get("name", "")),
            "email": data.get("email", ""),
            "phone": data.get("phone", ""),
            "subject": subject,
            "message": data.get("message", ""),
            "kind": kind,
        }
        company = data.get("company", "").strip()
        if company:
            normalized["message"] = f"Company: {company}\n\n{normalized['message']}"
        with transaction.atomic():
            enquiry = make_enquiry(normalized)
            if enquiry_type == "supplier":
                SupplierRegistration.objects.create(
                    enquiry=enquiry,
                    company_name=company or normalized["name"],
                    registration_number=data.get("registration_number", "Pending review"),
                    product_categories=data.get("product_categories") or data.get("message", ""),
                    website=data.get("website", ""),
                    address=data.get("address") or "To be confirmed",
                )
        return JsonResponse(
            {"reference": enquiry.reference, "status": enquiry.status, "routed_to": enquiry.routed_to},
            status=201,
        )
    except (ValidationError, TypeError) as error:
        return validation_response(
            error if isinstance(error, ValidationError) else ValidationError(str(error))
        )


@csrf_exempt
@api_view("POST")
def contact(request):
    try:
        enquiry = make_enquiry(json_body(request))
        return JsonResponse({"reference": enquiry.reference, "status": enquiry.status}, status=201)
    except ValidationError as error:
        return validation_response(error)


@csrf_exempt
@api_view("POST")
def quotation(request):
    try:
        data = json_body(request)
        with transaction.atomic():
            enquiry = make_enquiry(data, Enquiry.Kind.SALES)
            item = QuotationRequest(
                enquiry=enquiry,
                company=data.get("company", ""),
                product_interest=data.get("product_interest", ""),
                quantity=data.get("quantity", 1),
                budget=data.get("budget") or None,
                needed_by=data.get("needed_by") or None,
            )
            item.full_clean()
            item.save()
        return JsonResponse({"reference": enquiry.reference, "status": enquiry.status}, status=201)
    except (ValidationError, ValueError, TypeError) as error:
        return validation_response(error if isinstance(error, ValidationError) else ValidationError(str(error)))


@csrf_exempt
@api_view("POST")
def supplier(request):
    try:
        data = json_body(request)
        with transaction.atomic():
            enquiry = make_enquiry(data, Enquiry.Kind.WHOLESALE)
            registration = SupplierRegistration(
                enquiry=enquiry,
                company_name=data.get("company_name", ""),
                registration_number=data.get("registration_number", ""),
                product_categories=data.get("product_categories", ""),
                website=data.get("website", ""),
                address=data.get("address", ""),
            )
            registration.full_clean()
            registration.save()
        return JsonResponse({"reference": enquiry.reference, "status": enquiry.status}, status=201)
    except ValidationError as error:
        return validation_response(error)


@api_view("GET")
def routes(request):
    return JsonResponse(
        {"routes": {choice[0]: route_enquiry(choice[0]) for choice in Enquiry.Kind.choices}}
    )

