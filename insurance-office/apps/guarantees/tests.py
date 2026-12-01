"""تست‌های ضمانت: تغییر وضعیت با تاریخچه و استرداد."""
import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.core.utils import today_tehran
from apps.insurance import services
from apps.insurance.models import InsuranceGroup, InsuranceType

User = get_user_model()
CODE = "0013542419"


class GuaranteeFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="pass12345")
        self.user.user_permissions.add(*Permission.objects.filter(content_type__app_label="guarantees"))
        self.user.user_permissions.add(Permission.objects.get(content_type__app_label="accounts", codename="can_manage_users"))
        group = InsuranceGroup.objects.create(code="100", name="وسایل نقلیه")
        itype = InsuranceType.objects.create(group=group, code="100-01", name="شخص ثالث")
        today = today_tehran()
        record, _ = services.create_record(
            user=self.user,
            customer_data={"national_code": CODE, "first_name": "علی", "last_name": "رضایی", "phone": ""},
            record_data={
                "insurance_type_id": itype.pk, "insurance_company_id": None,
                "insurance_date": today, "amount_rial": 50_000_000,
                "payment_method": "cash", "advance_rial": 0,
                "cash_confirmed": True, "advance_confirmed": False, "description": "",
            },
            installments=[], cheques=[],
            guarantees=[{"sequence": 1, "guarantee_type": "promissory_note", "serial_number": "S1",
                         "amount_rial": 150_000_000, "received_date": today, "issuer_name": "علی رضایی", "description": ""}],
            idempotency_key="grt-1",
        )
        self.guarantee = record.guarantees.first()

    def test_return_guarantee_with_history(self):
        self.client.force_login(self.user)
        url = reverse("guarantee_status", args=[self.guarantee.pk])
        resp = self.client.post(url, {"new_status": "returned", "effective_at": "1404/02/01", "description": "تسویه"})
        self.assertTrue(resp.json()["ok"])
        self.guarantee.refresh_from_db()
        self.assertEqual(self.guarantee.status, "returned")
        self.assertIsNotNone(self.guarantee.returned_date)
        self.assertEqual(self.guarantee.events.count(), 1)
        event = self.guarantee.events.first()
        self.assertEqual(event.previous_status, "held")
        self.assertEqual(event.new_status, "returned")

    def test_same_status_rejected(self):
        self.client.force_login(self.user)
        url = reverse("guarantee_status", args=[self.guarantee.pk])
        resp = self.client.post(url, {"new_status": "held"})
        self.assertFalse(resp.json()["ok"])

    def test_guarantee_search_by_national_code_and_full_name(self):
        self.client.force_login(self.user)
        url = reverse("guarantees_list")
        for query in ("۰۰۱۳", "رضایی علی"):
            response = self.client.get(url, {"q": query})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["guarantees"].count(), 1)
        response = self.client.get(url, {"q": "مشتری ناموجود"})
        self.assertEqual(response.context["guarantees"].count(), 0)
