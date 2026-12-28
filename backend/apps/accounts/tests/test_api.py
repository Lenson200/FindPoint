from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.preorders.models import Quotation, ShipmentWeek

User = get_user_model()


class AccountApiTests(TestCase):
    def test_register_creates_customer_and_session(self):
        response = self.client.post(
            reverse("api:register"),
            data={
                "username": "customer",
                "email": "customer@example.com",
                "password": "A-strong-password-7391",
                "account_type": "wholesale",
                "company": "Example Limited",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(User.objects.get().customer_profile.account_type, "wholesale")
        self.assertEqual(self.client.get(reverse("api:profile")).status_code, 200)

    def test_protected_endpoint_requires_login(self):
        self.assertEqual(self.client.get(reverse("api:my-prices")).status_code, 401)

    def test_registration_links_existing_quotations_and_requests_approval(self):
        shipment = ShipmentWeek.objects.create(
            origin_country="Kenya",
            order_deadline=timezone.now() + timedelta(days=2),
            departure_date=timezone.localdate() + timedelta(days=3),
            estimated_arrival_date=timezone.localdate() + timedelta(days=4),
            estimated_delivery_date=timezone.localdate() + timedelta(days=5),
        )
        quotation = Quotation.objects.create(
            shipment=shipment,
            company_name="Example Limited",
            contact_name="Customer",
            contact_email="customer@example.com",
            customer_email="customer@example.com",
            phone="+97450000000",
            delivery_address="Doha",
        )

        response = self.client.post(
            reverse("api:register"),
            data={
                "username": "new-customer",
                "email": "customer@example.com",
                "password": "A-strong-password-7391",
                "account_type": "wholesale",
                "company": "Example Limited",
                "phone": "+97450000000",
                "address": "Doha",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["approval_status"], "pending")
        self.assertEqual(response.json()["linked_quotations"], 1)
        quotation.refresh_from_db()
        self.assertEqual(quotation.user.email, "customer@example.com")

