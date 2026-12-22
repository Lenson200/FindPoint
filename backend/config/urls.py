from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from django.urls import include, path


def legacy_preorders_redirect(request, path=""):
    destination = f"{settings.PREORDERS_PUBLIC_URL}{path}"
    if request.META.get("QUERY_STRING"):
        destination = f"{destination}?{request.META['QUERY_STRING']}"
    return redirect(destination, permanent=True)

urlpatterns = [
    path(f"{settings.DJANGO_ADMIN_PATH}/", admin.site.urls),
    path("api/v1/", include("api.urls")),
    path("customer/preorders/", include("apps.preorders.urls")),
    path("preorders/", legacy_preorders_redirect),
    path("preorders/<path:path>", legacy_preorders_redirect),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

