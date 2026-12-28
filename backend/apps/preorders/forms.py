from django import forms

from .models import ProduceProduct, Quotation, QuotationAcceptance, ShipmentWeek


class QuotationDetailsForm(forms.Form):
    company_name = forms.CharField(max_length=180)
    contact_name = forms.CharField(max_length=120)
    customer_email = forms.EmailField()
    phone = forms.CharField(max_length=30)
    delivery_address = forms.CharField(widget=forms.Textarea)
    delivery_option = forms.ChoiceField(choices=Quotation.DeliveryOption.choices)
    delivery_window = forms.CharField(max_length=160, required=False)
    payment_terms = forms.ChoiceField(choices=Quotation.PaymentTerms.choices)


class AcceptanceForm(forms.Form):
    method = forms.ChoiceField(choices=QuotationAcceptance.Method.choices)
    accepted_name = forms.CharField(max_length=120)
    designation = forms.CharField(max_length=120)
    company_name = forms.CharField(max_length=180)
    confirm_terms = forms.BooleanField(required=True)
    document = forms.FileField(required=False)

    def clean(self):
        cleaned = super().clean()
        if (
            cleaned.get("method") in (
                QuotationAcceptance.Method.SIGNED_QUOTATION,
                QuotationAcceptance.Method.PURCHASE_ORDER,
            )
            and not cleaned.get("document")
        ):
            self.add_error("document", "Upload the signed quotation or PO/LPO document.")
        if cleaned.get("document"):
            if cleaned["document"].size > 10 * 1024 * 1024:
                self.add_error("document", "The uploaded file must be 10 MB or smaller.")
            extension = cleaned["document"].name.rsplit(".", 1)[-1].lower()
            if extension not in {"pdf", "jpg", "jpeg", "png"}:
                self.add_error("document", "Upload a PDF, JPG or PNG file.")
        return cleaned


class ProductForm(forms.ModelForm):
    class Meta:
        model = ProduceProduct
        fields = (
            "name",
            "sku",
            "image",
            "country_of_origin",
            "box_weight_kg",
            "purchase_price_usd_per_kg",
            "selling_price_qar_per_kg",
            "description",
            "is_active",
        )


class ShipmentForm(forms.ModelForm):
    class Meta:
        model = ShipmentWeek
        fields = (
            "origin_country",
            "order_deadline",
            "departure_date",
            "estimated_arrival_date",
            "estimated_delivery_date",
            "preferred_delivery_at",
            "usd_to_qar_rate",
            "quotation_valid_hours",
            "status",
            "notes",
        )
        labels = {
            "origin_country": "Origin country",
            "order_deadline": "Customer order deadline",
            "preferred_delivery_at": "Preferred delivery date and time",
        }
        help_texts = {
            "origin_country": "The shipment ID and display name are generated automatically.",
        }
        widgets = {
            "order_deadline": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
            "departure_date": forms.DateInput(attrs={"type": "date"}),
            "estimated_arrival_date": forms.DateInput(attrs={"type": "date"}),
            "estimated_delivery_date": forms.DateInput(attrs={"type": "date"}),
            "preferred_delivery_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }
