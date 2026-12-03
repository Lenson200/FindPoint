from math import ceil

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.paginator import EmptyPage, Paginator
from django.db import IntegrityError, transaction
from django.http import JsonResponse

from api.common import errors_from_validation, json_body


def error_response(error):
    if isinstance(error, ValidationError):
        return JsonResponse({"errors": errors_from_validation(error)}, status=400)
    return JsonResponse({"detail": str(error)}, status=400)


def reject_query_password(request):
    if any(key.lower() == "password" for key in request.GET):
        return JsonResponse(
            {"detail": "Passwords must be supplied in the JSON request body."}, status=400
        )


def parse_bool(value):
    if isinstance(value, bool):
        return value
    normalized = str(value).lower()
    if normalized in ("1", "true", "yes", "on"):
        return True
    if normalized in ("0", "false", "no", "off", ""):
        return False
    raise ValidationError({"is_active": ["Enter true or false."]})


def paginated_response(request, queryset, serializer):
    try:
        page_number = int(request.GET.get("page", 1))
        page_size = int(request.GET.get("page_size", request.GET.get("limit", 25)))
    except (TypeError, ValueError):
        return JsonResponse({"detail": "page and page_size must be integers."}, status=400)
    if page_number < 1 or not 1 <= page_size <= 100:
        return JsonResponse(
            {"detail": "page must be positive and page_size must be between 1 and 100."},
            status=400,
        )
    if hasattr(queryset, "ordered") and not queryset.ordered:
        queryset = queryset.order_by("pk")
    paginator = Paginator(queryset, page_size)
    try:
        page = paginator.page(page_number)
    except EmptyPage:
        page = paginator.page(paginator.num_pages) if paginator.num_pages else []
    if not hasattr(page, "object_list"):
        results = []
    else:
        results = [serializer(item) for item in page.object_list]
    return JsonResponse(
        {
            "count": paginator.count,
            "page": page_number,
            "page_size": page_size,
            "pages": ceil(paginator.count / page_size) if paginator.count else 0,
            "next": page_number + 1 if hasattr(page, "has_next") and page.has_next() else None,
            "previous": (
                page_number - 1
                if hasattr(page, "has_previous") and page.has_previous()
                else None
            ),
            "results": results,
        }
    )


def filter_by_search(queryset, search, fields):
    from django.db.models import Q

    if not search:
        return queryset
    query = Q()
    for field in fields:
        query |= Q(**{field + "__icontains": search})
    return queryset.filter(query)


def get_object(model, pk, queryset=None):
    try:
        return (queryset or model.objects).get(pk=pk)
    except (ObjectDoesNotExist, ValueError, TypeError):
        return None


def update_instance(request, instance, fields, aliases=None):
    data = json_body(request)
    for source, target in (aliases or {}).items():
        if source in data and target not in data:
            data[target] = data.pop(source)
    allowed = set(fields)
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValidationError({key: ["Unknown field."] for key in unknown})
    changed = []
    for key, value in data.items():
        setattr(instance, key, value)
        changed.append(key)
    if not changed:
        raise ValidationError({"non_field_errors": ["At least one field is required."]})
    excluded = [field.name for field in instance._meta.fields if field.name not in changed]
    try:
        with transaction.atomic():
            instance.clean_fields(exclude=excluded)
            instance.clean()
            instance.validate_constraints(exclude=excluded)
            instance.save(update_fields=changed + (["updated_at"] if hasattr(instance, "updated_at") else []))
    except IntegrityError as error:
        raise ValidationError({"non_field_errors": [str(error).splitlines()[0]]})
    return instance, data


def create_instance(model, data, fields, defaults=None):
    unknown = sorted(set(data) - set(fields))
    if unknown:
        raise ValidationError({key: ["Unknown field."] for key in unknown})
    values = {key: data[key] for key in fields if key in data}
    values.update(defaults or {})
    instance = model(**values)
    try:
        with transaction.atomic():
            instance.full_clean()
            instance.save()
    except IntegrityError:
        raise ValidationError({"non_field_errors": ["A record with these values already exists."]})
    return instance
