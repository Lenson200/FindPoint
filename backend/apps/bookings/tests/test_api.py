from django.test import TestCase
from django.urls import reverse


class BookingApiTests(TestCase):
    def test_event_booking(self):
        response = self.client.post(
            reverse("api:event-booking"),
            data={
                "name": "Jane Doe",
                "email": "jane@example.com",
                "event_name": "Product launch",
                "event_date": "2030-05-20",
                "location": "London",
                "guest_count": 50,
                "event_type": "Corporate",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["reference"].startswith("EVT-"))

    def test_consultation_rejects_invalid_datetime(self):
        response = self.client.post(
            reverse("api:consultation"),
            data={
                "name": "Jane Doe",
                "email": "jane@example.com",
                "starts_at": "not-a-date",
                "topic": "Wholesale account",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("starts_at", response.json()["errors"])

