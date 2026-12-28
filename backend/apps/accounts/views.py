from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from api.common import api_view, json_body, require_auth, validation_response

from .models import CustomerProfile

User = get_user_model()


def link_existing_quotations(user):
    from apps.preorders.models import Quotation

    return Quotation.objects.filter(
        customer_email__iexact=user.email, user__isnull=True
    ).update(user=user)


@csrf_exempt
@api_view("POST")
def register(request):
    try:
        data = json_body(request)
        username = data.get("username", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        if not username or not email or not password:
            raise ValidationError("username, email and password are required.")
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError({"username": ["A user with this username already exists."]})
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({"email": ["A user with this email already exists."]})
        validate_password(password, User(username=username, email=email))
        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=data.get("first_name", "").strip(),
                last_name=data.get("last_name", "").strip(),
            )
            profile = CustomerProfile(
                user=user,
                account_type=data.get("account_type", CustomerProfile.AccountType.RETAIL),
                company=data.get("company", "").strip(),
                phone=data.get("phone", "").strip(),
                address=data.get("address", "").strip(),
            )
            profile.full_clean()
            profile.save()
            linked_quotations = link_existing_quotations(user)
        login(request, user)
        return JsonResponse(
            {
                "id": user.pk,
                "username": user.username,
                "email": user.email,
                "approval_status": profile.approval_status,
                "linked_quotations": linked_quotations,
                "dashboard_url": "/customer/preorders/my-quotations/",
                "detail": (
                    "Your customer access request was submitted for approval. "
                    "Existing quotations for your email are now linked to your account."
                ),
            },
            status=201,
        )
    except (ValidationError, TypeError) as error:
        return validation_response(error if isinstance(error, ValidationError) else ValidationError(str(error)))


@csrf_exempt
@api_view("POST")
def session_login(request):
    try:
        data = json_body(request)
        identifier = data.get("username", data.get("email", "")).strip()
        username = identifier
        if "@" in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            if matched_user:
                username = matched_user.get_username()
        user = authenticate(request, username=username, password=data.get("password", ""))
        if user is None:
            return JsonResponse({"detail": "Invalid credentials."}, status=401)
        linked_quotations = link_existing_quotations(user)
        login(request, user)
        approval_status = getattr(
            getattr(user, "customer_profile", None), "approval_status", "approved"
        )
        return JsonResponse(
            {
                "authenticated": True,
                "username": user.username,
                "email": user.email,
                "full_name": user.get_full_name(),
                "approval_status": approval_status,
                "linked_quotations": linked_quotations,
                "dashboard_url": "/customer/preorders/my-quotations/",
            }
        )
    except ValidationError as error:
        return validation_response(error)


@api_view("POST")
@require_auth
def session_logout(request):
    logout(request)
    return JsonResponse({"authenticated": False})


@api_view("GET")
@require_auth
def profile(request):
    customer = request.user.customer_profile
    return JsonResponse(
        {
            "username": request.user.username,
            "email": request.user.email,
            "first_name": request.user.first_name,
            "last_name": request.user.last_name,
            "account_type": customer.account_type,
            "company": customer.company,
            "phone": customer.phone,
            "is_approved_wholesale": customer.is_approved_wholesale,
            "approval_status": customer.approval_status,
        }
    )

