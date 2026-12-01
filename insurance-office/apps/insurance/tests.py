"""تست‌های ثبت بیمه: جمع مبالغ، اتمیک بودن، idempotency و snapshot رسید."""
import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.customers.models import Customer
from apps.insurance import services
from apps.insurance.models import InsuranceCompany, InsuranceGroup, InsuranceRecord, InsuranceType

User = get_user_model()
CODE = "0013542419"


class RecordCreationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="pass12345")
        group = InsuranceGroup.objects.create(code="100", name="وسایل نقلیه")
        self.itype = InsuranceType.objects.create(group=group, code="100-01", name="شخص ثالث")
        self.company = InsuranceCompany.objects.create(name="بیمه ایران")
        self.today = datetime.date(2025, 6, 1)

    def _kwargs(self, **over):
        kw = dict(
            user=self.user,
            customer_data={"national_code": CODE, "first_name": "علی", "last_name": "رضایی", "phone": ""},
            record_data={
                "insurance_type_id": self.itype.pk, "insurance_company_id": self.company.pk,
                "insurance_date": self.today,
                "amount_rial": 120_000_000, "payment_method": "installment", "advance_rial": 30_000_000,
                "cash_confirmed": False, "advance_confirmed": True, "description": "",
            },
            installments=[
                {"sequence": 1, "amount_rial": 30_000_000, "due_date": datetime.date(2025, 5, 1), "description": ""},
                {"sequence": 2, "amount_rial": 30_000_000, "due_date": datetime.date(2025, 6, 1), "description": ""},
                {"sequence": 3, "amount_rial": 30_000_000, "due_date": datetime.date(2025, 7, 1), "description": ""},
            ],
            cheques=[],
            guarantees=[{"sequence": 1, "guarantee_type": "promissory_note", "serial_number": "S1",
                         "amount_rial": 150_000_000, "received_date": self.today, "issuer_name": "علی رضایی", "description": ""}],
            idempotency_key="key-1",
        )
        kw.update(over)
        return kw

    def test_create_installment_record(self):
        record, created = services.create_record(**self._kwargs())
        self.assertTrue(created)
        self.assertEqual(record.installments.count(), 3)
        self.assertEqual(record.guarantees.count(), 1)
        self.assertFalse(hasattr(record, "tracking_number"))
        self.assertEqual(record.receipts.count(), 1)
        receipt = record.receipts.first()
        self.assertNotIn("tracking_number", receipt.snapshot)
        self.assertEqual(len(receipt.snapshot["installments"]), 3)
        self.assertEqual(len(receipt.snapshot["guarantees"]), 1)

    def test_sum_mismatch_rejected_and_rolled_back(self):
        kw = self._kwargs()
        kw["installments"] = [{"sequence": 1, "amount_rial": 10_000_000, "due_date": self.today, "description": ""}]
        with self.assertRaises(ValidationError):
            services.create_record(**kw)
        self.assertEqual(InsuranceRecord.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)

    def test_idempotency_returns_same_record(self):
        r1, c1 = services.create_record(**self._kwargs())
        r2, c2 = services.create_record(**self._kwargs())
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(r1.pk, r2.pk)
        self.assertEqual(InsuranceRecord.objects.count(), 1)

    def test_idempotency_key_rejects_different_payload(self):
        from django.core.exceptions import ValidationError
        services.create_record(**self._kwargs())
        changed = self._kwargs()
        changed["record_data"] = dict(changed["record_data"], description="محتوای متفاوت")
        with self.assertRaises(ValidationError):
            services.create_record(**changed)
        self.assertEqual(InsuranceRecord.objects.count(), 1)

    def test_guarantee_not_in_total(self):
        # ضمانت ۱۵۰ میلیون ریالی نباید در جمع مبلغ بیمه وارد شود
        record, _ = services.create_record(**self._kwargs())
        self.assertEqual(record.amount_rial, 120_000_000)
        self.assertEqual(record.guarantees.first().amount_rial, 150_000_000)

    def test_receipt_snapshot_immutable(self):
        record, _ = services.create_record(**self._kwargs())
        receipt = record.receipts.first()
        original_name = receipt.snapshot["customer"]["first_name"]
        customer = record.customer
        customer.first_name = "نام جدید"
        customer.save(update_fields=["first_name"])
        receipt.refresh_from_db()
        self.assertEqual(receipt.snapshot["customer"]["first_name"], original_name)

    def test_cheque_record(self):
        kw = self._kwargs()
        kw["record_data"] = dict(kw["record_data"], payment_method="cheque", advance_rial=0)
        kw["installments"] = []
        kw["cheques"] = [
            {"sequence": 1, "sayad_id": "1234567890123456", "serial_number": "", "bank_name": "ملی",
             "issuer_name": "علی رضایی", "amount_rial": 60_000_000,
             "received_date": self.today, "due_date": datetime.date(2025, 8, 1), "description": ""},
            {"sequence": 2, "sayad_id": "", "serial_number": "", "bank_name": "ملت",
             "issuer_name": "علی رضایی", "amount_rial": 60_000_000,
             "received_date": self.today, "due_date": datetime.date(2025, 9, 1), "description": ""},
        ]
        kw["guarantees"] = []
        record, created = services.create_record(**kw)
        self.assertTrue(created)
        self.assertEqual(record.cheques.count(), 2)
        self.assertEqual(record.cheques.first().status, "pending")


class SeedInsuranceCompanyTests(TestCase):
    def test_seed_leaves_only_iran_active_for_new_records(self):
        from django.core.management import call_command
        call_command("seed_initial", verbosity=0)
        active = list(InsuranceCompany.objects.filter(is_active=True).values_list("name", flat=True))
        self.assertEqual(active, ["بیمه ایران"])


class RecordSubmissionRedirectTests(TestCase):
    def test_success_returns_to_dashboard_without_auto_opening_print(self):
        from django.contrib.auth.models import Permission
        from django.urls import reverse
        user = User.objects.create_user(username="submitter", password="pass12345")
        perm = Permission.objects.get(content_type__app_label="insurance", codename="can_create_record")
        user.user_permissions.add(perm)
        group = InsuranceGroup.objects.create(code="100", name="وسایل نقلیه")
        itype = InsuranceType.objects.create(group=group, code="100-01", name="شخص ثالث")
        self.client.force_login(user)
        response = self.client.post(reverse("insurance_new"), {
            "idempotency_key": "dashboard-receipt-link-test",
            "national_code": "0013542419", "first_name": "آزمایشی", "last_name": "نمونه", "phone": "",
            "insurance_type_id": str(itype.pk), "insurance_company_id": "",
            "amount_rial": "10000000", "insurance_date": "1404/01/01",
            "policy_number": "", "description": "", "payment_method": "cash", "cash_confirmed": "1",
        })
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        stored_record = InsuranceRecord.objects.get(idempotency_key="dashboard-receipt-link-test")
        self.assertEqual(stored_record.amount_rial, 10_000_000)
        dashboard = self.client.get(reverse("dashboard"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertNotContains(dashboard, "چاپ رسید در تب جدید")
