"""تست‌های اقساط: معوق، پرداخت جزئی/کامل، برگشت و جلوگیری از اضافه‌پرداخت."""
import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.commitments.models import Cheque
from apps.core.utils import today_tehran
from apps.insurance import services
from apps.insurance.models import InsuranceGroup, InsuranceType

User = get_user_model()
CODE = "0013542419"


class InstallmentFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="pass12345")
        self.user.user_permissions.add(*Permission.objects.filter(content_type__app_label="commitments"))
        self.user.user_permissions.add(Permission.objects.get(content_type__app_label="accounts", codename="can_manage_users"))
        group = InsuranceGroup.objects.create(code="100", name="وسایل نقلیه")
        itype = InsuranceType.objects.create(group=group, code="100-01", name="شخص ثالث")
        today = today_tehran()
        self.past = today - datetime.timedelta(days=10)
        self.future = today + datetime.timedelta(days=10)
        record, _ = services.create_record(
            user=self.user,
            customer_data={"national_code": CODE, "first_name": "علی", "last_name": "رضایی", "phone": ""},
            record_data={
                "insurance_type_id": itype.pk, "insurance_company_id": None,
                "insurance_date": today, "amount_rial": 90_000_000,
                "payment_method": "installment", "advance_rial": 0,
                "cash_confirmed": False, "advance_confirmed": False, "description": "",
            },
            installments=[
                {"sequence": 1, "amount_rial": 30_000_000, "due_date": self.past, "description": ""},
                {"sequence": 2, "amount_rial": 30_000_000, "due_date": today, "description": ""},
                {"sequence": 3, "amount_rial": 30_000_000, "due_date": self.future, "description": ""},
            ],
            cheques=[], guarantees=[], idempotency_key="flow-1",
        )
        self.record = record
        self.inst_past, self.inst_today, self.inst_future = record.installments.order_by("sequence")

    def test_overdue_logic(self):
        self.assertTrue(self.inst_past.is_overdue())
        self.assertFalse(self.inst_today.is_overdue())  # سررسید امروز معوق نیست
        self.assertFalse(self.inst_future.is_overdue())
        # Evaluate queryset: catches annotation/property name collisions on dashboard.
        from apps.insurance.selectors import overdue_installments
        rows = list(overdue_installments())
        self.assertEqual([row.pk for row in rows], [self.inst_past.pk])
        self.assertEqual(rows[0].paid_rial, 0)

    def test_partial_payment(self):
        self.client.force_login(self.user)
        url = reverse("installment_payment", args=[self.inst_past.pk])
        resp = self.client.post(url, {
            "amount_rial": "10000000",  # ۱۰ میلیون ریال
            "paid_at": "1404/01/01",
            "idempotency_key": "pay-1",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["ok"])
        self.inst_past.refresh_from_db()
        self.assertEqual(self.inst_past.paid_rial, 10_000_000)
        self.assertEqual(self.inst_past.remaining_rial, 20_000_000)
        self.assertTrue(self.inst_past.is_overdue())  # مانده گذشته همچنان معوق است

    def test_full_payment_clears_overdue(self):
        self.client.force_login(self.user)
        url = reverse("installment_payment", args=[self.inst_past.pk])
        resp = self.client.post(url, {
            "amount_rial": "30000000",
            "paid_at": "1404/01/01",
            "idempotency_key": "pay-2",
        })
        self.assertTrue(resp.json()["ok"])
        self.inst_past.refresh_from_db()
        self.assertEqual(self.inst_past.remaining_rial, 0)
        self.assertFalse(self.inst_past.is_overdue())

    def test_overpayment_rejected(self):
        self.client.force_login(self.user)
        url = reverse("installment_payment", args=[self.inst_past.pk])
        resp = self.client.post(url, {
            "amount_rial": "99999999",
            "paid_at": "1404/01/01",
            "idempotency_key": "pay-3",
        })
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["ok"])

    def test_reversal_restores_balance(self):
        self.client.force_login(self.user)
        pay_url = reverse("installment_payment", args=[self.inst_past.pk])
        self.client.post(pay_url, {"amount_rial": "30000000", "paid_at": "1404/01/01", "idempotency_key": "pay-4"})
        payment = self.inst_past.payments.get(kind="payment")
        rev_url = reverse("payment_reverse", args=[payment.pk])
        resp = self.client.post(rev_url, {"amount_rial": "10000000", "paid_at": "1404/01/02", "description": "ثبت برگشت لازم است", "idempotency_key": "rev-1"})
        self.assertTrue(resp.json()["ok"])
        self.inst_past.refresh_from_db()
        self.assertEqual(self.inst_past.paid_rial, 20_000_000)
        self.assertEqual(self.inst_past.remaining_rial, 10_000_000)

    def test_overdue_list_excludes_settled(self):
        from apps.insurance import selectors
        self.assertEqual(selectors.overdue_installments().count(), 1)
        self.client.force_login(self.user)
        url = reverse("installment_payment", args=[self.inst_past.pk])
        self.client.post(url, {"amount_rial": "30000000", "paid_at": "1404/01/01", "idempotency_key": "pay-5"})
        self.assertEqual(selectors.overdue_installments().count(), 0)

    def test_overdue_search_by_national_code_and_full_name(self):
        self.client.force_login(self.user)
        url = reverse("installments_overdue")
        for query in ("۰۰۱۳", "رضایی علی"):
            response = self.client.get(url, {"q": query})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["summary"]["count"], 1)
            self.assertEqual(len(response.context["items"]), 1)
        response = self.client.get(url, {"q": "مشتری ناموجود"})
        self.assertEqual(response.context["summary"]["count"], 0)

    def test_cheque_search_by_national_code_and_name(self):
        Cheque.objects.create(
            insurance_record=self.record, sequence=1, amount_rial=10_000_000,
            received_date=today_tehran(), due_date=self.future,
        )
        self.client.force_login(self.user)
        url = reverse("cheques_list")
        for query in ("۰۰۱۳", "علی رضایی"):
            response = self.client.get(url, {"q": query})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["cheques"].count(), 1)
        response = self.client.get(url, {"q": "مشتری ناموجود"})
        self.assertEqual(response.context["cheques"].count(), 0)
