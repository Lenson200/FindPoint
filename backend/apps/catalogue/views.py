from datetime import date

from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404

from api.common import api_view, require_auth

from .models import Category, Product


@api_view("GET")
def categories(request):
    values = Category.objects.filter(is_active=True).values("id", "name", "slug", "description")
    return JsonResponse({"results": list(values)})


def effective_price(product, user):
    if not user.is_authenticated:
        return str(product.base_price)
    prices = product.customer_prices.filter(
        user=user,
        is_active=True,
    ).filter(Q(valid_from__isnull=True) | Q(valid_from__lte=date.today())).filter(
        Q(valid_until__isnull=True) | Q(valid_until__gte=date.today())
    )
    selected = prices.order_by("-minimum_quantity").first()
    return str(selected.price if selected else product.base_price)


@api_view("GET")
def products(request):
    queryset = Product.objects.filter(is_active=True).select_related("category")
    category = request.GET.get("category")
    wholesale = request.GET.get("wholesale")
    query = request.GET.get("q")
    if category:
        queryset = queryset.filter(category__slug=category)
    if wholesale is not None:
        queryset = queryset.filter(is_wholesale=wholesale.lower() in ("1", "true", "yes"))
    if query:
        queryset = queryset.filter(Q(name__icontains=query) | Q(sku__icontains=query))
    results = [
        {
            "id": product.pk,
            "sku": product.sku,
            "name": product.name,
            "name_ar": product.name_ar,
            "slug": product.slug,
            "description": product.description,
            "description_ar": product.description_ar,
            "image_url": product.image.url if product.image else product.image_url,
            "category": product.category.slug,
            "unit": product.unit,
            "price": effective_price(product, request.user),
            "minimum_order_quantity": product.minimum_order_quantity,
            "is_wholesale": product.is_wholesale,
        }
        for product in queryset
    ]
    return JsonResponse({"results": results})


@api_view("GET")
def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category"), slug=slug, is_active=True
    )
    return JsonResponse(
        {
            "id": product.pk,
            "sku": product.sku,
            "name": product.name,
            "name_ar": product.name_ar,
            "slug": product.slug,
            "description": product.description,
            "description_ar": product.description_ar,
            "image_url": product.image.url if product.image else product.image_url,
            "category": {"id": product.category_id, "name": product.category.name, "slug": product.category.slug},
            "unit": product.unit,
            "price": effective_price(product, request.user),
            "minimum_order_quantity": product.minimum_order_quantity,
            "is_wholesale": product.is_wholesale,
        }
    )


@api_view("GET")
@require_auth
def my_prices(request):
    prices = request.user.customer_prices.filter(is_active=True).select_related("product")
    return JsonResponse(
        {
            "results": [
                {
                    "product": price.product.slug,
                    "sku": price.product.sku,
                    "price": str(price.price),
                    "minimum_quantity": price.minimum_quantity,
                    "valid_from": price.valid_from,
                    "valid_until": price.valid_until,
                }
                for price in prices
            ]
        }
    )

