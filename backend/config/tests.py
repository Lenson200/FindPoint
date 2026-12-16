import json
import logging
import sys
from types import SimpleNamespace
from unittest.mock import patch

import MySQLdb
from django.test import SimpleTestCase
from django.urls import reverse

from config.logging import RequestErrorFormatter
from config.settings import database_config


class DatabaseConfigTests(SimpleTestCase):
    @patch("config.settings.DEBUG", True)
    @patch("config.settings.MySQLdb.connect")
    def test_mysql_is_used_when_available(self, connect):
        with patch.dict(
            "os.environ",
            {
                "DATABASE_URL": (
                    "mysql://testuser@db.example:3307/custom"
                    "?unix_socket=%2Fcloudsql%2Fproject%3Aregion%3Ainstance"
                )
            },
            clear=True,
        ):
            database = database_config()
        self.assertEqual(database["ENGINE"], "django.db.backends.mysql")
        self.assertEqual(database["NAME"], "custom")
        connect.assert_called_once_with(
            db="custom",
            user="testuser",
            host="db.example",
            port=3307,
            unix_socket="/cloudsql/project:region:instance",
            connect_timeout=3,
        )

    @patch("config.settings.DEBUG", True)
    @patch("config.settings.MySQLdb.connect", side_effect=MySQLdb.OperationalError("unavailable"))
    def test_unavailable_mysql_falls_back_with_warning(self, connect):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertLogs("config.settings", level="WARNING") as logs:
                database = database_config()
        self.assertEqual(database["ENGINE"], "django.db.backends.sqlite3")
        self.assertIn("not synchronized", logs.output[0])
        connect.assert_called_once()

    @patch("config.settings.DEBUG", True)
    @patch("config.settings.MySQLdb.connect", side_effect=MySQLdb.ProgrammingError("invalid"))
    def test_invalid_configuration_is_not_hidden(self, connect):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(MySQLdb.ProgrammingError):
                database_config()
        connect.assert_called_once()

    @patch("config.settings.DEBUG", False)
    @patch("config.settings.MySQLdb.connect")
    def test_production_does_not_fall_back(self, connect):
        with patch.dict("os.environ", {"DATABASE_URL": "mysql://localhost/findpoint"}, clear=True):
            database = database_config()
        self.assertEqual(database["ENGINE"], "django.db.backends.mysql")
        connect.assert_not_called()

    @patch("config.settings.DEBUG", True)
    @patch("config.settings.MySQLdb.connect")
    def test_explicit_sqlite_does_not_probe_mysql(self, connect):
        with patch.dict("os.environ", {"DATABASE_URL": "sqlite:///db.sqlite3"}, clear=True):
            database = database_config()
        self.assertEqual(database["ENGINE"], "django.db.backends.sqlite3")
        connect.assert_not_called()


class RequestErrorLoggingTests(SimpleTestCase):
    def test_admin_is_available_only_at_the_configured_path(self):
        response = self.client.get(
            "/findpoint-admin-9e7c2d4a81b6f305c2a94e71/login/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 404)

    def test_request_error_logs_without_request_data_or_exception_message(self):
        try:
            raise ValueError("private secret")
        except ValueError:
            record = logging.LogRecord(
                "django.request", logging.ERROR, __file__, 1,
                "private request data", (), sys.exc_info(),
            )
        record.status_code = 500
        record.request = SimpleNamespace(
            resolver_match=SimpleNamespace(view_name="api:contact"),
            body=b"private request data",
        )
        formatted = RequestErrorFormatter().format(record)
        entry = json.loads(formatted)
        self.assertEqual(entry["severity"], "ERROR")
        self.assertEqual(entry["status"], 500)
        self.assertEqual(entry["view"], "api:contact")
        self.assertEqual(entry["exception"], "ValueError")
        self.assertTrue(entry["frames"])
        self.assertNotIn("private", formatted)

    def test_validation_failure_is_logged_by_django(self):
        with self.assertLogs("django.request", level="WARNING") as logs:
            response = self.client.post(
                reverse("api:contact"),
                data="{invalid json",
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(logs.records[0].status_code, 400)

    def test_unhandled_exception_is_logged_without_its_message(self):
        self.client.raise_request_exception = False
        with patch("apps.enquiries.views.make_enquiry", side_effect=ValueError("private secret")):
            with self.assertLogs("django.request", level="ERROR") as logs:
                response = self.client.post(
                    reverse("api:contact"), data={}, content_type="application/json",
                )
        self.assertEqual(response.status_code, 500)
        formatted = RequestErrorFormatter().format(logs.records[0])
        self.assertEqual(json.loads(formatted)["exception"], "ValueError")
        self.assertNotIn("private secret", formatted)
