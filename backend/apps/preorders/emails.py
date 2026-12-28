from django.conf import settings
from django.core.mail import EmailMessage
from django.urls import reverse

from .pdf import quotation_pdf


def send_quotation(request, quotation, pdf_content=None):
    relative_url = reverse("preorders:quotation", args=[quotation.reference, quotation.access_token])
    quote_url = (
        f"{settings.PUBLIC_SITE_URL}{relative_url}"
        if settings.PUBLIC_SITE_URL
        else request.build_absolute_uri(relative_url)
    )
    email = EmailMessage(
        f"Quotation {quotation.reference} - FindPoint Trading & Services",
        (
            f"Hello {quotation.contact_name},\n\n"
            f"Your quotation for {quotation.shipment.name} is ready.\n\n"
            f"View and accept it securely: {quote_url}\n\n"
            f"This quotation expires at {quotation.expires_at:%d %b %Y %H:%M}.\n"
        ),
        settings.DEFAULT_FROM_EMAIL,
        [quotation.customer_email],
    )
    email.attach(
        f"{quotation.reference}.pdf",
        pdf_content if pdf_content is not None else quotation_pdf(quotation),
        "application/pdf",
    )
    email.send(fail_silently=False)


def send_sales_order_confirmation(request, order):
    quotation = order.quotation
    preferred_delivery = (
        quotation.preferred_delivery_at.strftime("%d %b %Y %H:%M")
        if quotation.preferred_delivery_at
        else quotation.delivery_window
        or quotation.shipment.estimated_delivery_date.strftime("%d %b %Y")
    )
    relative_url = reverse(
        "preorders:quotation",
        args=[quotation.reference, quotation.access_token],
    )
    quote_url = (
        f"{settings.PUBLIC_SITE_URL}{relative_url}"
        if settings.PUBLIC_SITE_URL
        else request.build_absolute_uri(relative_url)
    )
    email = EmailMessage(
        f"Sales order {order.reference} - FindPoint Trading & Services",
        (
            f"Hello {quotation.contact_name},\n\n"
            f"FindPoint has processed your quotation {quotation.reference} as "
            f"sales order {order.reference}.\n\n"
            f"View the order: {quote_url}\n"
            f"Preferred delivery: {preferred_delivery}\n\n"
            "Please contact FindPoint Operations if any delivery details need changing."
        ),
        settings.DEFAULT_FROM_EMAIL,
        [quotation.customer_email],
    )
    email.attach(
        f"{quotation.reference}.pdf",
        quotation_pdf(quotation),
        "application/pdf",
    )
    email.send(fail_silently=False)

