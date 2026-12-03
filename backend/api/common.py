import json
from functools import wraps

from django.core.exceptions import ValidationError
from django.http import JsonResponse


def api_view(*methods):
    allowed = tuple(methods)

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method == "OPTIONS":
                response = JsonResponse({})
                response["Access-Control-Allow-Methods"] = ", ".join(allowed + ("OPTIONS",))
                response["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken"
                return response
            if request.method not in allowed:
                return JsonResponse({"detail": "Method not allowed."}, status=405)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def json_body(request):
    try:
        return json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValidationError("Invalid JSON body.")


def errors_from_validation(error):
    if hasattr(error, "message_dict"):
        return error.message_dict
    return {"non_field_errors": error.messages}


def validation_response(error):
    return JsonResponse({"errors": errors_from_validation(error)}, status=400)


def require_auth(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        return view(request, *args, **kwargs)

    return wrapper


def require_staff(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        if not (request.user.is_staff or request.user.is_superuser):
            return JsonResponse({"detail": "Staff access required."}, status=403)
        return view(request, *args, **kwargs)

    return wrapper

