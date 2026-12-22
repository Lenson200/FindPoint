from django.urls import Resolver404, resolve


class PreorderTrailingSlashMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        if (
            path.startswith(("/customer/preorders/", "/preorders/"))
            and not path.endswith("/")
        ):
            try:
                resolve(f"{path}/")
            except Resolver404:
                pass
            else:
                request.path_info = f"{path}/"
        return self.get_response(request)


class CorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        origin = request.headers.get("Origin")
        from django.conf import settings

        if origin and (settings.DEBUG or origin in settings.CORS_ALLOWED_ORIGINS):
            response["Access-Control-Allow-Origin"] = origin
            response["Vary"] = "Origin"
            if settings.CORS_ALLOW_CREDENTIALS:
                response["Access-Control-Allow-Credentials"] = "true"
        return response

