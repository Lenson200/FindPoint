from datetime import timedelta
from decimal import Decimal
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import CustomerProfile
from apps.bookings.models import ConsultationAppointment, EventBooking
from apps.catalogue.models import Category, CustomerPrice, Product
from apps.enquiries.models import Enquiry, SupplierRegistration
from apps.orders.models import Order, TrackingEvent

User = get_user_model()


class OperationsApiTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username="ops", email="ops@example.com", password="Secure-ops-password-2", is_staff=True
        )
        self.customer = User.objects.create_user(
            username="customer", email="customer@example.com", password="Secure-customer-password-2"
        )
        self.profile = CustomerProfile.objects.create(
            user=self.customer, account_type=CustomerProfile.AccountType.WHOLESALE
        )
        self.category = Category.objects.create(name="Food", slug="food")
        self.product = Product.objects.create(
            category=self.category, sku="FOOD-1", name="Food item", slug="food-item",
            base_price=Decimal("5.00")
        )

    def login_staff(self):
        self.client.force_login(self.staff)

    def test_staff_authentication_and_explicit_permissions(self):
        anonymous = self.client.get(reverse("api:ops-dashboard"))
        self.assertEqual(anonymous.status_code, 401)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("api:ops-dashboard")).status_code, 403)
        self.client.logout()

        response = self.client.post(
            reverse("api:ops-staff-login"),
            data={"username": "ops", "password": "Secure-ops-password-2"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["user"]["is_staff"])
        self.assertIn("csrf_token", response.json())
        self.assertEqual(self.client.get(reverse("api:ops-staff-me")).status_code, 200)

    def test_staff_login_never_accepts_query_password(self):
        response = self.client.post(
            reverse("api:ops-staff-login") + "?password=Secure-ops-password-2",
            data={"username": "ops"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_only_superusers_can_create_staff_accounts(self):
        self.login_staff()
        denied = self.client.post(
            reverse("api:ops-staff-accounts"),
            data={
                "username": "new-staff",
                "email": "new-staff@example.com",
                "password": "Secure-new-staff-password-3",
            },
            content_type="application/json",
        )
        self.assertEqual(denied.status_code, 403)

        self.staff.is_superuser = True
        self.staff.save(update_fields=["is_superuser"])
        created = self.client.post(
            reverse("api:ops-staff-accounts"),
            data={
                "username": "new-staff",
                "email": "new-staff@example.com",
                "first_name": "New",
                "last_name": "Staff",
                "password": "Secure-new-staff-password-3",
            },
            content_type="application/json",
        )
        self.assertEqual(created.status_code, 201)
        new_staff = User.objects.get(username="new-staff")
        self.assertTrue(new_staff.is_staff)
        self.assertTrue(new_staff.check_password("Secure-new-staff-password-3"))
        self.assertFalse(new_staff.is_superuser)

    def test_staff_registration_requires_company_email_and_admin_approval(self):
        rejected_domain = self.client.post(
            reverse("api:ops-staff-register"),
            data={
                "username": "outsider",
                "email": "person@example.com",
                "password": "Secure-outside-password-3",
            },
            content_type="application/json",
        )
        self.assertEqual(rejected_domain.status_code, 400)
        self.assertFalse(User.objects.filter(username="outsider").exists())

        registered = self.client.post(
            reverse("api:ops-staff-register"),
            data={
                "username": "pending.staff",
                "email": "pending.staff@findpointco.com",
                "first_name": "Pending",
                "last_name": "Staff",
                "password": "Secure-pending-password-3",
            },
            content_type="application/json",
        )
        self.assertEqual(registered.status_code, 201)
        pending = User.objects.get(username="pending.staff")
        self.assertTrue(pending.is_staff)
        self.assertFalse(pending.is_active)

        login = self.client.post(
            reverse("api:ops-staff-login"),
            data={
                "username": "pending.staff",
                "password": "Secure-pending-password-3",
            },
            content_type="application/json",
        )
        self.assertEqual(login.status_code, 401)

        self.login_staff()
        forbidden = self.client.post(
            reverse("api:ops-staff-approve", kwargs={"pk": pending.pk})
        )
        self.assertEqual(forbidden.status_code, 403)
        self.staff.is_superuser = True
        self.staff.save(update_fields=["is_superuser"])
        approved = self.client.post(
            reverse("api:ops-staff-approve", kwargs={"pk": pending.pk})
        )
        self.assertEqual(approved.status_code, 200)
        pending.refresh_from_db()
        self.assertTrue(pending.is_active)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        STAFF_PASSWORD_RESET_URL="https://www.findpointco.com/operations-private",
    )
    def test_staff_password_reset_uses_single_use_email_link(self):
        requested = self.client.post(
            reverse("api:ops-staff-password-reset"),
            data={"email": self.staff.email},
            content_type="application/json",
        )
        self.assertEqual(requested.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        reset_url = mail.outbox[0].body.split("https://", 1)[1].splitlines()[0]
        query = dict(part.split("=", 1) for part in reset_url.split("?", 1)[1].split("&"))

        changed = self.client.post(
            reverse("api:ops-staff-password-reset-confirm"),
            data={
                "uid": query["uid"],
                "token": query["token"],
                "new_password": "A-different-secure-password-4",
            },
            content_type="application/json",
        )
        self.assertEqual(changed.status_code, 200)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password("A-different-secure-password-4"))

        reused = self.client.post(
            reverse("api:ops-staff-password-reset-confirm"),
            data={
                "uid": query["uid"],
                "token": query["token"],
                "new_password": "Another-secure-password-5",
            },
            content_type="application/json",
        )
        self.assertEqual(reused.status_code, 400)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_does_not_reveal_unknown_or_customer_accounts(self):
        for email in ("unknown@example.com", self.customer.email):
            response = self.client.post(
                reverse("api:ops-staff-password-reset"),
                data={"email": email},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_staff_can_change_password_with_current_password(self):
        self.login_staff()
        response = self.client.post(
            reverse("api:ops-staff-password"),
            data={
                "current_password": "Secure-ops-password-2",
                "new_password": "Even-more-secure-password-3",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password("Even-more-secure-password-3"))

    def test_dashboard_returns_authenticated_operational_overview(self):
        enquiry = Enquiry.objects.create(
            name="Buyer",
            email="buyer@example.com",
            subject="Request a quotation",
            message="Please send current pricing",
            kind=Enquiry.Kind.SALES,
        )
        self.login_staff()

        response = self.client.get(reverse("api:ops-dashboard"))

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["counts"]["customers_pending_approval"], 1)
        self.assertEqual(body["counts"]["open_enquiries"], 1)
        self.assertEqual(body["counts"]["active_products"], 1)
        self.assertIn("generated_at", body)
        self.assertTrue(
            any(
                item["id"] == f"enquiry-{enquiry.pk}"
                and item["type"] == "enquiry"
                and item["message"]
                for item in body["notifications"]
            )
        )
        self.assertTrue(
            any(item["type"] == "customer_approval" for item in body["notifications"])
        )

    def test_product_image_upload_and_excel_audit_export(self):
        self.login_staff()
        uploaded = SimpleUploadedFile(
            "catalogue.webp", b"test-image-content", content_type="image/webp"
        )

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            upload = self.client.post(
                reverse("api:ops-product-image", kwargs={"pk": self.product.pk}),
                {"image": uploaded},
            )
            self.assertEqual(upload.status_code, 200)
            self.product.refresh_from_db()
            self.assertTrue(self.product.image.name.endswith(".webp"))
            self.assertIn("/media/", upload.json()["image_url"])

            audit = self.client.get(
                reverse("api:ops-audit-export"),
                {"section": "products"},
            )
            self.assertEqual(audit.status_code, 200)
            self.assertIn("text/csv", audit["Content-Type"])
            self.assertIn("image_url", audit.content.decode("utf-8-sig"))
            self.assertIn("Food item", audit.content.decode("utf-8-sig"))

    def test_notifications_are_staff_only_and_include_pending_work(self):
        self.assertEqual(
            self.client.get(reverse("api:ops-notifications")).status_code, 401
        )
        self.login_staff()

        response = self.client.get(reverse("api:ops-notifications"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["type"], "customer_approval")
        self.assertTrue(response.json()["results"][0]["unread"])

    def test_enquiry_can_be_filtered_and_assigned(self):
        enquiry = Enquiry.objects.create(
            name="Buyer",
            email="buyer@example.com",
            subject="Need stock",
            message="Please contact me",
            kind=Enquiry.Kind.SALES,
        )
        self.login_staff()
        response = self.client.patch(
            reverse("api:ops-enquiry-detail", kwargs={"pk": enquiry.pk}),
            data={
                "status": Enquiry.Status.IN_PROGRESS,
                "department": "sales",
                "assigned_staff_id": self.staff.pk,
                "notes": "Called customer",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.assigned_to, self.staff)
        self.assertEqual(enquiry.notes, "Called customer")
        listing = self.client.get(
            reverse("api:ops-enquiries"),
            {"status": Enquiry.Status.IN_PROGRESS, "department": "sales"},
        )
        self.assertEqual(listing.json()["count"], 1)

    def test_customer_review_and_catalogue_crud(self):
        self.login_staff()
        approved = self.client.post(
            reverse("api:ops-customer-approve", kwargs={"pk": self.profile.pk})
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.is_approved_wholesale)
        self.assertEqual(self.profile.reviewed_by, self.staff)

        created = self.client.post(
            reverse("api:ops-products"),
            data={
                "category_id": self.category.pk,
                "sku": "DRINK-1",
                "name": "Tea",
                "slug": "tea",
                "base_price": "2.50",
            },
            content_type="application/json",
        )
        self.assertEqual(created.status_code, 201)
        changed = self.client.patch(
            reverse("api:ops-product-detail", kwargs={"pk": created.json()["id"]}),
            data={"is_active": False, "base_price": "3.00"},
            content_type="application/json",
        )
        self.assertEqual(changed.status_code, 200)
        self.assertFalse(changed.json()["is_active"])

    def test_product_identifiers_are_generated_when_omitted(self):
        self.login_staff()
        response = self.client.post(
            reverse("api:ops-products"),
            data={
                "category_id": self.category.pk,
                "name": "Fresh Premium Dates",
                "base_price": "12.50",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["slug"], "fresh-premium-dates")
        self.assertTrue(response.json()["sku"].startswith("FP-FO-"))

    def test_supplier_booking_order_and_price_management(self):
        enquiry = Enquiry.objects.create(
            name="Supplier", email="supplier@example.com", subject="Register",
            message="Registration", kind=Enquiry.Kind.WHOLESALE
        )
        supplier = SupplierRegistration.objects.create(
            enquiry=enquiry, company_name="Supply Ltd", registration_number="REG-1",
            product_categories="Food", address="Doha"
        )
        event = EventBooking.objects.create(
            name="Host", email="host@example.com", event_name="Launch",
            event_date=timezone.localdate() + timedelta(days=5), location="Doha",
            guest_count=10, event_type="Corporate"
        )
        consultation = ConsultationAppointment.objects.create(
            name="Client", email="client@example.com",
            starts_at=timezone.now() + timedelta(days=2), duration_minutes=30, topic="Growth"
        )
        order = Order.objects.create(
            reference="OPS-1", customer=self.customer, delivery_address="Doha"
        )
        self.login_staff()

        for model, name in (
            (supplier, "ops-supplier-detail"),
            (event, "ops-event-detail"),
            (consultation, "ops-consultation-detail"),
        ):
            response = self.client.patch(
                reverse(f"api:{name}", kwargs={"pk": model.pk}),
                data={"status": "in_progress"} if name == "ops-supplier-detail" else {"status": "confirmed"},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)

        price = self.client.post(
            reverse("api:ops-customer-prices"),
            data={
                "user_id": self.customer.pk,
                "product_id": self.product.pk,
                "price": "4.25",
                "minimum_quantity": 5,
            },
            content_type="application/json",
        )
        self.assertEqual(price.status_code, 201)
        tracking = self.client.post(
            reverse("api:ops-order-tracking-events", kwargs={"order_id": order.pk}),
            data={
                "status": Order.Status.CONFIRMED,
                "description": "Order confirmed",
                "occurred_at": timezone.now().isoformat(),
            },
            content_type="application/json",
        )
        self.assertEqual(tracking.status_code, 201)
        self.assertEqual(TrackingEvent.objects.count(), 1)

    def test_pagination_and_invalid_status_are_validated(self):
        self.login_staff()
        invalid_page = self.client.get(reverse("api:ops-products"), {"page_size": 101})
        self.assertEqual(invalid_page.status_code, 400)
        invalid_status = self.client.patch(
            reverse("api:ops-event-detail", kwargs={"pk": 999}),
            data={"status": "impossible"},
            content_type="application/json",
        )
        self.assertEqual(invalid_status.status_code, 404)
