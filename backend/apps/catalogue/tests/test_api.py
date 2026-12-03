from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import CustomerProfile
from apps.catalogue.models import Category, CustomerPrice, Product

User = get_user_model()


class CatalogueApiTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Packaging", slug="packaging")
        self.product = Product.objects.create(
            category=self.category,
            sku="PACK-01",
            name="Wholesale Box",
            slug="wholesale-box",
            base_price=Decimal("12.50"),
            is_wholesale=True,
        )

    def test_catalogue_lists_active_products(self):
        response = self.client.get(reverse("api:products"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["price"], "12.50")

    def test_logged_in_customer_receives_specific_price(self):
        user = User.objects.create_user(username="trade", password="A-secure-password-2")
        CustomerProfile.objects.create(user=user, account_type="wholesale")
        CustomerPrice.objects.create(
            user=user, product=self.product, price=Decimal("9.75"), minimum_quantity=10
        )
        self.client.force_login(user)

        response = self.client.get(reverse("api:products"))

        self.assertEqual(response.json()["results"][0]["price"], "9.75")

