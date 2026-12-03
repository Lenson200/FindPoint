from django.conf import settings

ROUTES = {
    "general": "info@findpointco.com",
    "sales": "sales@findpointco.com",
    "support": "admin@findpointco.com",
    "wholesale": "sales@findpointco.com",
}


def route_enquiry(kind):
    configured = dict(getattr(settings, "ENQUIRY_ROUTES", {}))
    return configured.get(kind, ROUTES.get(kind, ROUTES["general"]))

