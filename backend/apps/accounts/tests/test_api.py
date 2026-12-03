from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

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

