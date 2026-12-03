from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import CustomerProfile
from apps.orders.models import Order

User = get_user_model()


class OrderApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="order-user", email="order@example.com", password="A-secure-password-2"
        )
        CustomerProfile.objects.create(user=self.user)
        self.order = Order.objects.create(
            reference="FP-10001", customer=self.user, delivery_address="10 Test Street"
        )

    def test_owner_can_track_order(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("api:order-track", kwargs={"reference": self.order.reference})
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "pending")

    def test_guest_tracking_requires_matching_email(self):
        response = self.client.get(
            reverse("api:order-track", kwargs={"reference": self.order.reference}),
            {"email": "order@example.com"},
        )
        self.assertEqual(response.status_code, 200)

        missing = self.client.get(
            reverse("api:order-track", kwargs={"reference": self.order.reference})
        )
        self.assertEqual(missing.status_code, 400)

