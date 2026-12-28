from datetime import timedelta
from decimal import Decimal
import json
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.preorders.models import (
    CustomerCredit,
    Invoice,
    ProduceProduct,
    Quotation,
    QuotationAcceptance,
    QuotationLine,
    SalesOrder,
    ShipmentWeek,
    WeeklyCapacity,
)
from apps.preorders.services import (
    accept_quotation,
    calculate_line,
    confirm_quotation,
    issue_quotation,
)

User = get_user_model()


class PreorderCalculationTests(TestCase):
    def setUp(self):
        self.product = ProduceProduct.objects.create(
            name="Test Passion Fruit",
            sku="TEST-PASSION",
            box_weight_kg=Decimal("5.00"),
            selling_price_qar_per_kg=Decimal("10.00"),
        )
        self.shipment = ShipmentWeek.objects.create(
            code="WEEK-TEST",
            name="Weekly Test Shipment",
            origin_country="Kenya",
            order_deadline=timezone.now() + timedelta(days=2),
            departure_date=timezone.localdate() + timedelta(days=3),
            estimated_arrival_date=timezone.localdate() + timedelta(days=5),
            estimated_delivery_date=timezone.localdate() + timedelta(days=6),
            status=ShipmentWeek.Status.OPEN,
            quotation_valid_hours=24,
        )
        self.capacity = WeeklyCapacity.objects.create(
            shipment=self.shipment,
            product=self.product,
            planned_kg=Decimal("100.00"),
        )

    def make_quotation(self):
        return Quotation.objects.create(
            shipment=self.shipment,
            company_name="ABC Grocery",
            contact_name="Buyer",
            contact_email="buyer@abc.example",
            customer_email="buyer@abc.example",
            phone="+97450000000",
            delivery_address="Doha",
            payment_terms=Quotation.PaymentTerms.COD,
        )

    def test_full_box_rounds_up_and_exact_weight_does_not_adjust(self):
        full_box = calculate_line(
            self.capacity,
            Decimal("37.00"),
            QuotationLine.OrderingPolicy.FULL_BOX,
        )
        exact = calculate_line(
            self.capacity,
            Decimal("37.00"),
            QuotationLine.OrderingPolicy.EXACT_WEIGHT,
        )

        self.assertEqual(full_box["boxes"], 8)
        self.assertEqual(full_box["actual_quantity_kg"], Decimal("40.00"))
        self.assertEqual(full_box["rounding_difference_kg"], Decimal("3.00"))
        self.assertEqual(full_box["line_total_qar"], Decimal("400.00"))
        self.assertEqual(exact["boxes"], 8)
        self.assertEqual(exact["actual_quantity_kg"], Decimal("37.00"))
        self.assertEqual(exact["line_total_qar"], Decimal("370.00"))

    def test_capacity_rejects_requested_quantity_above_remaining(self):
        with self.assertRaises(ValidationError):
            calculate_line(
                self.capacity,
                Decimal("101.00"),
                QuotationLine.OrderingPolicy.FULL_BOX,
            )

    def test_issued_quote_reserves_capacity_through_confirmation(self):
        staff = User.objects.create_user("ops", password="secure-password-3", is_staff=True)
        quote = self.make_quotation()
        values = calculate_line(
            self.capacity,
            Decimal("37.00"),
            QuotationLine.OrderingPolicy.FULL_BOX,
        )
        QuotationLine.objects.create(quotation=quote, **values)
        issue_quotation(quote)
        accept_quotation(quote)

        self.capacity.refresh_from_db()
        self.assertEqual(self.capacity.reserved_kg, Decimal("40"))
        self.assertEqual(self.capacity.remaining_kg, Decimal("60"))
        order = confirm_quotation(quote, staff)

        self.capacity.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.CONFIRMED)
        self.assertEqual(self.capacity.reserved_kg, Decimal("40.00"))
        self.assertEqual(self.capacity.remaining_kg, Decimal("60.00"))
        self.assertTrue(Invoice.objects.filter(quotation=quote).exists())

    def test_net_terms_require_approved_credit_and_available_limit(self):
        quote = self.make_quotation()
        quote.payment_terms = Quotation.PaymentTerms.NET_7
        quote.save(update_fields=["payment_terms"])
        values = calculate_line(
            self.capacity,
            Decimal("5.00"),
            QuotationLine.OrderingPolicy.FULL_BOX,
        )
        QuotationLine.objects.create(quotation=quote, **values)

        with self.assertRaises(ValidationError):
            issue_quotation(quote)

        credit = CustomerCredit.objects.create(
            email=quote.customer_email,
            company_name=quote.company_name,
            credit_limit_qar=Decimal("1000.00"),
            allowed_terms="net_7",
            is_approved=True,
        )
        issue_quotation(quote)
        self.assertEqual(credit.credit_limit_qar, Decimal("1000.00"))


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PreorderCustomerFlowTests(TestCase):
    def setUp(self):
        self.product = ProduceProduct.objects.create(
            name="Portal Avocados",
            sku="PORTAL-AVO",
            box_weight_kg=Decimal("4.00"),
            selling_price_qar_per_kg=Decimal("12.50"),
        )
        self.shipment = ShipmentWeek.objects.create(
            code="WEEK-PORTAL",
            name="Portal Shipment",
            origin_country="Kenya",
            order_deadline=timezone.now() + timedelta(days=2),
            departure_date=timezone.localdate() + timedelta(days=3),
            estimated_arrival_date=timezone.localdate() + timedelta(days=5),
            estimated_delivery_date=timezone.localdate() + timedelta(days=6),
            status=ShipmentWeek.Status.OPEN,
        )
        self.capacity = WeeklyCapacity.objects.create(
            shipment=self.shipment,
            product=self.product,
            planned_kg=Decimal("80.00"),
        )

    def quote_data(self):
        return {
            "company_name": "Green Market",
            "contact_name": "Operations Buyer",
            "customer_email": "buyer@greenmarket.example",
            "phone": "+97451112222",
            "delivery_address": "Industrial Area, Doha",
            "delivery_option": Quotation.DeliveryOption.SCHEDULED,
            "delivery_window": "08:00-12:00",
            "payment_terms": Quotation.PaymentTerms.COD,
            f"quantity_{self.capacity.pk}": "37",
            f"policy_{self.capacity.pk}": QuotationLine.OrderingPolicy.FULL_BOX,
        }

    @override_settings(ALLOWED_HOSTS=["testserver"])
    def test_preorder_client_errors_are_logged_without_exposing_details(self):
        with patch("apps.preorders.views.client_error_logger.error") as logger:
            response = self.client.post(
                reverse("preorders:client-error"),
                data=json.dumps({"source": "preorder-form-error"}),
                content_type="application/json",
                HTTP_ORIGIN="http://testserver",
            )

        self.assertEqual(response.status_code, 204)
        logger.assert_called_once()
        self.assertEqual(
            logger.call_args.kwargs["extra"]["client_source"],
            "preorder-form-error",
        )

    def test_preorder_client_error_rejects_unknown_sources(self):
        response = self.client.post(
            reverse("preorders:client-error"),
            data=json.dumps({"source": "arbitrary-error", "message": "secret"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

    def test_guest_reviews_rounding_then_receives_pdf_and_email(self):
        draft = self.client.post(
            reverse("preorders:start", args=[self.shipment.pk]),
            self.quote_data(),
        )
        quotation = Quotation.objects.get()
        self.assertRedirects(
            draft,
            reverse(
                "preorders:quotation",
                args=[quotation.reference, quotation.access_token],
            ),
        )
        self.assertEqual(quotation.status, Quotation.Status.DRAFT)
        self.assertEqual(quotation.lines.get().actual_quantity_kg, Decimal("40.00"))
        credit = CustomerCredit.objects.get(email=quotation.customer_email)
        self.assertEqual(credit.credit_limit_qar, Decimal("1000.00"))
        self.assertFalse(credit.is_approved)

        issued = self.client.post(
            reverse(
                "preorders:issue", args=[quotation.reference, quotation.access_token]
            ),
            {"approve_rounding": "on"},
            follow=True,
        )
        self.assertEqual(issued.status_code, 200)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.ISSUED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(mail.outbox[0].attachments)
        self.assertIn(
            "https://www.findpointco.com/customer/preorders/quotations/",
            mail.outbox[0].body,
        )
        self.assertNotIn("run.app", mail.outbox[0].body)

        pdf = self.client.get(
            reverse(
                "preorders:quotation-pdf",
                args=[quotation.reference, quotation.access_token],
            )
        )
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_legacy_preorder_urls_redirect_to_customer_route(self):
        response = self.client.get("/preorders/shipments/123/?source=portal")

        self.assertRedirects(
            response,
            "https://www.findpointco.com/customer/preorders/shipments/123/?source=portal",
            status_code=301,
            fetch_redirect_response=False,
        )

    def test_generated_preorder_urls_use_customer_route(self):
        url = reverse("preorders:start", args=[self.shipment.pk])

        self.assertEqual(
            url,
            f"/customer/preorders/shipments/{self.shipment.pk}/",
        )

    def test_preorder_backend_accepts_proxy_path_without_trailing_slash(self):
        response = self.client.get(
            f"/customer/preorders/shipments/{self.shipment.pk}"
        )

        self.assertEqual(response.status_code, 200)

    def test_quotation_pdf_generation_does_not_require_logo_file(self):
        draft = self.client.post(
            reverse("preorders:start", args=[self.shipment.pk]),
            self.quote_data(),
        )
        quotation = Quotation.objects.get()
        self.assertRedirects(
            draft,
            reverse(
                "preorders:quotation",
                args=[quotation.reference, quotation.access_token],
            ),
        )

        with patch("apps.preorders.pdf._logo_path", return_value=None):
            issued = self.client.post(
                reverse(
                    "preorders:issue",
                    args=[quotation.reference, quotation.access_token],
                ),
                {"approve_rounding": "on"},
                follow=True,
            )

        self.assertEqual(issued.status_code, 200)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.ISSUED)
        self.assertTrue(mail.outbox[0].attachments[0][1].startswith(b"%PDF"))

    @patch("apps.preorders.views.send_quotation", side_effect=OSError("SMTP unavailable"))
    def test_email_failure_does_not_fail_generated_quotation(self, _send_quotation):
        self.client.post(
            reverse("preorders:start", args=[self.shipment.pk]),
            self.quote_data(),
        )
        quotation = Quotation.objects.get()

        response = self.client.post(
            reverse(
                "preorders:issue",
                args=[quotation.reference, quotation.access_token],
            ),
            {"approve_rounding": "on"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.ISSUED)
        self.assertContains(
            response,
            "Email delivery failed, but you can download the PDF here.",
        )

    def test_pdf_failure_rolls_back_quotation_issue_and_capacity(self):
        self.client.post(
            reverse("preorders:start", args=[self.shipment.pk]),
            self.quote_data(),
        )
        quotation = Quotation.objects.get()

        with patch(
            "apps.preorders.views.quotation_pdf",
            side_effect=RuntimeError("PDF renderer unavailable"),
        ):
            response = self.client.post(
                reverse(
                    "preorders:issue",
                    args=[quotation.reference, quotation.access_token],
                ),
                {"approve_rounding": "on"},
                follow=True,
            )

        self.assertEqual(response.status_code, 200)
        quotation.refresh_from_db()
        self.capacity.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.DRAFT)
        self.assertEqual(self.capacity.reserved_kg, Decimal("0.00"))
        self.assertContains(
            response,
            "The quotation PDF could not be generated.",
        )

    def test_customer_can_edit_issued_quantity_and_capacity_reconciles(self):
        self.client.post(
            reverse("preorders:start", args=[self.shipment.pk]),
            self.quote_data(),
        )
        quotation = Quotation.objects.get()
        self.client.post(
            reverse(
                "preorders:issue",
                args=[quotation.reference, quotation.access_token],
            ),
            {"approve_rounding": "on"},
        )
        self.capacity.refresh_from_db()
        self.assertEqual(self.capacity.reserved_kg, Decimal("40.00"))

        response = self.client.post(
            reverse(
                "preorders:edit",
                args=[quotation.reference, quotation.access_token],
            ),
            {
                f"quantity_{self.capacity.pk}": "20",
                f"policy_{self.capacity.pk}": QuotationLine.OrderingPolicy.FULL_BOX,
            },
        )

        self.assertEqual(response.status_code, 302)
        quotation.refresh_from_db()
        self.capacity.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.DRAFT)
        self.assertEqual(quotation.lines.get().actual_quantity_kg, Decimal("20.00"))
        self.assertEqual(self.capacity.reserved_kg, Decimal("0.00"))
        self.assertEqual(self.capacity.remaining_kg, Decimal("80.00"))

        issue_quotation(quotation)
        self.capacity.refresh_from_db()
        self.assertEqual(self.capacity.reserved_kg, Decimal("20.00"))
        self.assertEqual(self.capacity.remaining_kg, Decimal("60.00"))

    def test_sales_and_invoice_documents_are_generated(self):
        staff = User.objects.create_superuser(
            "admin", "admin@findpointco.com", "secure-admin-password-3"
        )
        self.client.force_login(staff)
        quotation = Quotation.objects.create(
            shipment=self.shipment,
            company_name="Green Market",
            contact_name="Operations Buyer",
            contact_email="buyer@greenmarket.example",
            customer_email="buyer@greenmarket.example",
            phone="+97451112222",
            delivery_address="Doha",
        )
        QuotationLine.objects.create(
            quotation=quotation,
            product=self.product,
            requested_quantity_kg=Decimal("4"),
            box_weight_kg=Decimal("4"),
            boxes=1,
            actual_quantity_kg=Decimal("4"),
            ordering_policy=QuotationLine.OrderingPolicy.FULL_BOX,
            unit_price_qar_per_kg=Decimal("12.50"),
            rounding_difference_kg=Decimal("0"),
            line_total_qar=Decimal("50"),
        )
        issue_quotation(quotation)
        accept_quotation(quotation)
        order = confirm_quotation(quotation, staff)
        documents = [
            reverse("preorders:operations-order-pdf", args=[order.pk]),
            reverse("preorders:operations-delivery-note", args=[order.pk]),
            reverse(
                "preorders:operations-invoice-pdf",
                args=[order.quotation.invoice.pk],
            ),
            reverse("preorders:operations-supplier-po", args=[self.shipment.pk]),
        ]
        for url in documents:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertTrue(response.content.startswith(b"%PDF"))

    def test_invoice_pdf_failure_returns_service_unavailable(self):
        staff = User.objects.create_superuser(
            "invoice-admin", "invoice@findpointco.com", "secure-admin-password-3"
        )
        self.client.force_login(staff)
        quotation = self.make_quotation_with_line()
        issue_quotation(quotation)
        accept_quotation(quotation)
        order = confirm_quotation(quotation, staff)

        with patch(
            "apps.preorders.views.invoice_pdf",
            side_effect=ValueError("renderer unavailable"),
        ):
            response = self.client.get(
                reverse(
                    "preorders:operations-invoice-pdf",
                    args=[order.quotation.invoice.pk],
                )
            )

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "invoice PDF could not be generated", status_code=503)

    def test_shipment_delivery_time_is_copied_to_quotation(self):
        preferred = timezone.now() + timedelta(days=5)
        self.shipment.preferred_delivery_at = preferred
        self.shipment.save(update_fields=["preferred_delivery_at"])

        response = self.client.post(
            reverse("preorders:start", args=[self.shipment.pk]),
            self.quote_data(),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Quotation.objects.get().preferred_delivery_at,
            preferred,
        )

    def test_staff_can_close_an_expired_quotation(self):
        staff = User.objects.create_superuser(
            "close-admin", "close@findpointco.com", "secure-admin-password-3"
        )
        self.client.force_login(staff)
        quotation = self.make_quotation_with_line()
        quotation.status = Quotation.Status.EXPIRED
        quotation.save(update_fields=["status"])

        response = self.client.post(
            reverse("preorders:operations-quotation", args=[quotation.pk]),
            {
                "action": "close",
                "closure_reason": "The shipment week expired.",
            },
        )

        self.assertRedirects(response, reverse("preorders:operations-quotations"))
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.CLOSED)
        self.assertEqual(quotation.closure_reason, "The shipment week expired.")
        self.assertEqual(quotation.closed_by, staff)

    def test_staff_can_process_unaccepted_quotation_as_sales_order(self):
        staff = User.objects.create_superuser(
            "sales-admin", "sales@findpointco.com", "secure-admin-password-3"
        )
        self.client.force_login(staff)
        quotation = self.make_quotation_with_line()
        issue_quotation(quotation)

        response = self.client.post(
            reverse("preorders:operations-quotation", args=[quotation.pk]),
            {"action": "process-sales"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.CONFIRMED)
        self.assertTrue(SalesOrder.objects.filter(quotation=quotation).exists())
        self.assertTrue(Invoice.objects.filter(quotation=quotation).exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(quotation.sales_order.reference, mail.outbox[0].subject)

    def make_quotation_with_line(self):
        quotation = Quotation.objects.create(
            shipment=self.shipment,
            company_name="Green Market",
            contact_name="Operations Buyer",
            contact_email="buyer@greenmarket.example",
            customer_email="buyer@greenmarket.example",
            phone="+97451112222",
            delivery_address="Doha",
        )
        QuotationLine.objects.create(
            quotation=quotation,
            **calculate_line(
                self.capacity,
                Decimal("4"),
                QuotationLine.OrderingPolicy.FULL_BOX,
            ),
        )
        return quotation

    def test_staff_sales_report_with_and_without_orders(self):
        staff = User.objects.create_user("reports", password="secure-password-3", is_staff=True)
        self.client.force_login(staff)
        url = reverse("preorders:operations-reports")

        response = self.client.get(url)
        self.assertContains(response, "No confirmed sales yet.")
        self.assertEqual(response.context["sales"], Decimal("0"))

        self.product.purchase_price_usd_per_kg = Decimal("2.00")
        self.product.save(update_fields=["purchase_price_usd_per_kg"])
        quotation = Quotation.objects.create(
            shipment=self.shipment,
            company_name="Green Market",
            contact_name="Operations Buyer",
            contact_email="buyer@greenmarket.example",
            customer_email="buyer@greenmarket.example",
            phone="+97451112222",
            delivery_address="Doha",
        )
        QuotationLine.objects.create(
            quotation=quotation,
            **calculate_line(self.capacity, Decimal("4"), QuotationLine.OrderingPolicy.FULL_BOX),
        )
        issue_quotation(quotation)
        accept_quotation(quotation)
        confirm_quotation(quotation, staff)
        invoice = quotation.invoice
        invoice.balance_due_qar = Decimal("30.00")
        invoice.save(update_fields=["balance_due_qar"])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Portal Avocados")
        self.assertEqual(response.context["sales"], Decimal("50.00"))
        self.assertEqual(response.context["paid"], Decimal("20.00"))
        self.assertEqual(response.context["outstanding"], Decimal("30.00"))
        self.assertEqual(
            response.context["products"],
            [{
                "product": "Portal Avocados",
                "quantity": Decimal("4.00"),
                "boxes": 1,
                "revenue": Decimal("50.00"),
                "cost": Decimal("29.12"),
                "margin": Decimal("20.88"),
            }],
        )

    def test_reports_export_detailed_excel_compatible_audit(self):
        staff = User.objects.create_user(
            "audit", password="secure-password-3", is_staff=True
        )
        self.client.force_login(staff)
        quotation = self.make_quotation_with_line()
        issue_quotation(quotation)
        accept_quotation(quotation)
        confirm_quotation(quotation, staff)

        response = self.client.get(reverse("preorders:operations-reports-audit"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        content = response.content.decode("utf-8-sig")
        self.assertIn("Quotation line", content)
        self.assertIn(quotation.reference, content)
        self.assertIn("Portal Avocados", content)

    def test_staff_consolidation_shows_confirmed_order_items(self):
        staff = User.objects.create_user("consolidation", password="secure-password-3", is_staff=True)
        self.client.force_login(staff)
        url = reverse("preorders:operations-consolidation", args=[self.shipment.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["rows"]), [])

        quotation = Quotation.objects.create(
            shipment=self.shipment,
            company_name="Green Market",
            contact_name="Operations Buyer",
            contact_email="buyer@greenmarket.example",
            customer_email="buyer@greenmarket.example",
            phone="+97451112222",
            delivery_address="Doha",
        )
        QuotationLine.objects.create(
            quotation=quotation,
            **calculate_line(self.capacity, Decimal("4"), QuotationLine.OrderingPolicy.FULL_BOX),
        )
        issue_quotation(quotation)
        accept_quotation(quotation)
        order = confirm_quotation(quotation, staff)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["rows"]),
            [{
                "product__name": "Portal Avocados",
                "product__box_weight_kg": Decimal("4.00"),
                "quantity": Decimal("4.00"),
                "boxes": 1,
            }],
        )

        order.status = SalesOrder.Status.CANCELLED
        order.save(update_fields=["status"])
        response = self.client.get(url)
        self.assertEqual(list(response.context["rows"]), [])

    def test_digital_acceptance_records_identity_and_version(self):
        quotation = Quotation.objects.create(
            shipment=self.shipment,
            company_name="Green Market",
            contact_name="Operations Buyer",
            contact_email="buyer@greenmarket.example",
            customer_email="buyer@greenmarket.example",
            phone="+97451112222",
            delivery_address="Doha",
        )
        QuotationLine.objects.create(
            quotation=quotation,
            product=self.product,
            requested_quantity_kg=Decimal("4"),
            box_weight_kg=Decimal("4"),
            boxes=1,
            actual_quantity_kg=Decimal("4"),
            ordering_policy=QuotationLine.OrderingPolicy.FULL_BOX,
            unit_price_qar_per_kg=Decimal("12.50"),
            rounding_difference_kg=Decimal("0"),
            line_total_qar=Decimal("50"),
        )
        issue_quotation(quotation)

        response = self.client.post(
            reverse(
                "preorders:accept",
                args=[quotation.reference, quotation.access_token],
            ),
            {
                "method": "digital",
                "accepted_name": "Operations Buyer",
                "designation": "Purchasing Manager",
                "company_name": "Green Market",
                "confirm_terms": "on",
            },
            HTTP_USER_AGENT="mobile-browser",
        )

        self.assertEqual(response.status_code, 302)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.ACCEPTED)
        self.assertEqual(quotation.acceptance.quotation_version, quotation.version)
        self.assertEqual(quotation.acceptance.accepted_name, "Operations Buyer")
        self.assertEqual(quotation.acceptance.user_agent, "mobile-browser")

    def test_staff_downloads_acceptance_document_from_storage(self):
        staff = User.objects.create_superuser(
            "acceptance-admin",
            "acceptance@findpointco.com",
            "secure-admin-password-4",
        )
        self.client.force_login(staff)
        quotation = Quotation.objects.create(
            shipment=self.shipment,
            company_name="Green Market",
            contact_name="Operations Buyer",
            contact_email="buyer@greenmarket.example",
            customer_email="buyer@greenmarket.example",
            phone="+97451112222",
            delivery_address="Doha",
            status=Quotation.Status.ACCEPTED,
        )
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            QuotationAcceptance.objects.create(
                quotation=quotation,
                method=QuotationAcceptance.Method.SIGNED_QUOTATION,
                accepted_name="Operations Buyer",
                designation="Purchasing Manager",
                company_name="Green Market",
                accepted_terms="Accepted terms",
                quotation_version=quotation.version,
                document=SimpleUploadedFile(
                    "accepted.pdf", b"%PDF-test-document", content_type="application/pdf"
                ),
            )

            response = self.client.get(
                reverse(
                    "preorders:operations-acceptance-document",
                    args=[quotation.pk],
                )
            )

            self.assertEqual(response.status_code, 200)
            self.assertTrue(
                response["Content-Disposition"].startswith(
                    'attachment; filename="accepted.pdf"'
                )
            )
            self.assertEqual(b"".join(response.streaming_content), b"%PDF-test-document")

    def test_production_domains_are_allowed_even_with_environment_overrides(self):
        self.assertIn("findpointco.com", settings.ALLOWED_HOSTS)
        self.assertIn("www.findpointco.com", settings.ALLOWED_HOSTS)
        self.assertIn(
            "findpoint-api-64556029925.me-central1.run.app",
            settings.ALLOWED_HOSTS,
        )

    def test_staff_capacity_page_loads_and_updates_atomically(self):
        staff = User.objects.create_superuser(
            "capacity-admin",
            "capacity@findpointco.com",
            "secure-admin-password-4",
        )
        self.client.force_login(staff)
        url = reverse("preorders:operations-capacity", args=[self.shipment.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            url,
            {
                f"planned_{self.product.pk}": "120",
                f"price_{self.product.pk}": "13.75",
            },
        )
        self.assertRedirects(response, url)
        self.capacity.refresh_from_db()
        self.assertEqual(self.capacity.planned_kg, Decimal("120.00"))
        self.assertEqual(
            self.capacity.selling_price_qar_per_kg, Decimal("13.75")
        )
        self.assertTrue(self.capacity.is_enabled)

        response = self.client.post(
            url,
            {
                f"planned_{self.product.pk}": "-1",
                f"price_{self.product.pk}": "14",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.capacity.refresh_from_db()
        self.assertEqual(self.capacity.planned_kg, Decimal("120.00"))
        self.assertContains(response, "Capacity and price cannot be negative.")

    def test_shipment_id_and_name_are_generated_when_omitted(self):
        staff = User.objects.create_superuser(
            "shipment-admin",
            "shipment@findpointco.com",
            "secure-admin-password-4",
        )
        self.client.force_login(staff)
        departure = timezone.localdate() + timedelta(days=14)
        response = self.client.post(
            reverse("preorders:operations-shipment-new"),
            {
                "origin_country": "Uganda",
                "order_deadline": (
                    timezone.now() + timedelta(days=10)
                ).strftime("%Y-%m-%dT%H:%M"),
                "departure_date": departure.isoformat(),
                "estimated_arrival_date": (
                    departure + timedelta(days=2)
                ).isoformat(),
                "estimated_delivery_date": (
                    departure + timedelta(days=3)
                ).isoformat(),
                "usd_to_qar_rate": "3.6400",
                "quotation_valid_hours": "48",
                "status": ShipmentWeek.Status.DRAFT,
                "notes": "",
            },
        )

        self.assertRedirects(response, reverse("preorders:operations-dashboard"))
        shipment = ShipmentWeek.objects.get(origin_country="Uganda")
        self.assertRegex(shipment.code, r"^SHP-\d{8}-[A-F0-9]{8}$")
        self.assertEqual(
            shipment.name,
            f"Uganda fresh produce shipment - {departure:%d %b %Y}",
        )

