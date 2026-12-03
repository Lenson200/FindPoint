from django.http import JsonResponse
from django.shortcuts import get_object_or_404

from api.common import api_view, require_auth

from .models import Order


@api_view("GET")
@require_auth
def orders(request):
    results = request.user.orders.values(
        "reference", "status", "currency", "tracking_reference", "placed_at"
    )
    return JsonResponse({"results": list(results)})


@api_view("GET")
def track_order(request, reference):
    queryset = Order.objects.prefetch_related("tracking_events", "items__product")
    if request.user.is_authenticated:
        order = get_object_or_404(queryset, reference=reference, customer=request.user)
    else:
        email = request.GET.get("email", "").strip()
        if not email:
            return JsonResponse({"detail": "email is required for guest tracking."}, status=400)
        order = get_object_or_404(
            queryset, reference__iexact=reference, customer__email__iexact=email
        )
    return JsonResponse(
        {
            "reference": order.reference,
            "status": order.status,
            "tracking_reference": order.tracking_reference,
            "placed_at": order.placed_at,
            "items": [
                {
                    "sku": item.product.sku,
                    "name": item.product.name,
                    "quantity": item.quantity,
                    "unit_price": str(item.unit_price),
                    "line_total": str(item.line_total),
                }
                for item in order.items.all()
            ],
            "events": [
                {
                    "status": event.status,
                    "description": event.description,
                    "location": event.location,
                    "occurred_at": event.occurred_at,
                }
                for event in order.tracking_events.all()
            ],
        }
    )

