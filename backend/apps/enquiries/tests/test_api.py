from django.test import TestCase
from django.urls import reverse

from apps.enquiries.models import Enquiry


class EnquiryApiTests(TestCase):
    def test_website_enquiry_maps_fields_and_routes_department(self):
        response = self.client.post(
            reverse("api:web-enquiry"),
            data={
                "full_name": "Amal Hassan",
                "company": "Hospitality Co",
                "email": "amal@example.com",
                "phone": "+974 5555 5555",
                "enquiry_type": "quotation",
                "message": "We need a recurring coffee supply.",
                "consent": "true",
            },
            content_type="application/json",
            HTTP_ORIGIN="http://localhost:3000",
        )

        self.assertEqual(response.status_code, 201)
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.name, "Amal Hassan")
        self.assertEqual(enquiry.kind, Enquiry.Kind.SALES)
        self.assertEqual(enquiry.routed_to, "sales@findpointco.com")
        self.assertIn("Hospitality Co", enquiry.message)

    def test_contact_enquiry_is_created_and_routed(self):
        response = self.client.post(
            reverse("api:contact"),
            data={
                "name": "Jane Doe",
                "email": "jane@example.com",
                "subject": "A question",
                "message": "Please call me.",
                "kind": "support",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.status, Enquiry.Status.ROUTED)
        self.assertEqual(enquiry.routed_to, "admin@findpointco.com")

    def test_supplier_website_enquiry_reaches_supplier_queue(self):
        response = self.client.post(
            reverse("api:web-enquiry"),
            data={
                "full_name": "Mariam Ali",
                "company": "Fresh Supply Trading",
                "email": "mariam@example.com",
                "phone": "+974 5555 5555",
                "enquiry_type": "supplier",
                "message": "We supply fresh produce and premium dates.",
                "registration_number": "CR-12345",
                "address": "Industrial Area, Doha",
                "product_categories": "Fresh produce and premium dates",
                "country_of_supply": "Kenya",
                "requirements_accepted": "true",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        supplier = Enquiry.objects.get().supplier_registration
        self.assertEqual(supplier.company_name, "Fresh Supply Trading")
        self.assertIn("fresh produce", supplier.product_categories.lower())
        self.assertTrue(supplier.requirements_accepted)

    def test_supplier_submission_requires_self_service_acknowledgement(self):
        response = self.client.post(
            reverse("api:web-enquiry"),
            data={
                "full_name": "Mariam Ali",
                "company": "Fresh Supply Trading",
                "email": "mariam@example.com",
                "phone": "+974 5555 5555",
                "enquiry_type": "supplier",
                "message": "We supply fresh produce.",
                "registration_number": "CR-12345",
                "address": "Doha",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("requirements_accepted", response.json()["errors"])

    def test_contact_rejects_invalid_email(self):
        response = self.client.post(
            reverse("api:contact"),
            data={"name": "Jane", "email": "invalid", "subject": "Hello", "message": "Hello"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json()["errors"])

    def test_quotation_creates_linked_request(self):
        response = self.client.post(
            reverse("api:quotation"),
            data={
                "name": "Purchasing",
                "email": "buy@example.com",
                "subject": "Quote required",
                "message": "Pricing please",
                "product_interest": "Packaging",
                "quantity": 100,
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Enquiry.objects.get().kind, Enquiry.Kind.SALES)
        self.assertTrue(Enquiry.objects.get().quotation)

