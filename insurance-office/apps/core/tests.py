import datetime

from django.core.exceptions import ValidationError
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from apps.approvals.models import ApprovalRequest
from django.contrib.auth import get_user_model

from apps.core.utils import format_rial, parse_jalali_date, parse_money_rial, to_jalali_str

class CsrfDebugEndpointTests(TestCase):
    @override_settings(DEBUG=True)
    def test_returns_browser_scoped_token_and_cookie(self):
        client = Client(enforce_csrf_checks=True)
        response = client.get("/dev/csrf/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["csrfToken"]), 64)
        self.assertIn("csrftoken", response.cookies)
        self.assertIn("no-store", response["Cache-Control"])

    @override_settings(DEBUG=False)
    def test_endpoint_hidden_in_production(self):
        response = self.client.get("/dev/csrf/")
        self.assertEqual(response.status_code, 404)


class DashboardApprovedShortcutTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_superuser(
            username="dashboard-manager", email="manager@example.invalid", password="pass12345"
        )
        self.employee = User.objects.create_user(username="dashboard-staff", password="pass12345")
        self.approval = ApprovalRequest.objects.create(
            action=ApprovalRequest.ACTION_RECORD_CANCEL, target_id=1, payload={},
            summary="ابطال بیمه‌نامه", status=ApprovalRequest.STATUS_APPROVED,
            requested_by=self.employee, reviewed_by=self.manager, reviewed_at=timezone.now(),
        )

    def test_manager_sees_recent_approved_request_shortcut(self):
        self.client.force_login(self.manager)
        response = self.client.get("/app/")
        self.assertContains(response, "درخواست‌های تأییدشده")
        self.assertContains(response, "درخواست ابطال ثبت بیمه")
        self.assertContains(response, "status=approved")

    def test_non_manager_does_not_see_manager_shortcut(self):
        self.client.force_login(self.employee)
        response = self.client.get("/app/")
        self.assertNotContains(response, "درخواست‌های تأییدشده")


class MoneyAndDateTests(SimpleTestCase):
    def test_rial_input_is_preserved_as_integer(self):
        self.assertEqual(parse_money_rial("۱,۲۳۴"), 1_234)
        self.assertEqual(format_rial(1_234), "۱,۲۳۴ ریال")

    def test_float_money_rejected(self):
        with self.assertRaises(ValueError):
            parse_money_rial("12.5")

    def test_overflow_rejected(self):
        with self.assertRaises(ValueError):
            parse_money_rial(2**63)

    def test_jalali_roundtrip(self):
        date = parse_jalali_date("۱۴۰۴/۰۱/۰۱")
        self.assertEqual(to_jalali_str(date), "1404/01/01")
