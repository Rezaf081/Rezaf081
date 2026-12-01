"""End-to-end tests for manager approval of sensitive employee actions."""
import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.approvals.models import ApprovalRequest
from apps.commitments.models import Cheque, Installment, InstallmentPayment
from apps.core.utils import today_tehran
from apps.guarantees.models import Guarantee
from apps.insurance import services as insurance_services
from apps.insurance.models import InsuranceCompany, InsuranceGroup, InsuranceRecord, InsuranceType

User = get_user_model()
CODE = "0013542419"


class ManagerApprovalFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_initial", verbosity=0)
        cls.employee_group = Group.objects.get(name="کارمند")
        cls.manager_group = Group.objects.get(name="مدیر دفتر")

    def setUp(self):
        self.employee = User.objects.create_user(username="employee-approval", password="pass12345")
        self.employee.groups.add(self.employee_group)
        self.manager = User.objects.create_user(username="manager-approval", password="pass12345")
        self.manager.groups.add(self.manager_group)
        self.insurance_type = InsuranceType.objects.get(code="100-01")
        company = InsuranceCompany.objects.get(name="بیمه ایران")
        self.record, _ = insurance_services.create_record(
            user=self.employee,
            customer_data={"national_code": CODE, "first_name": "علی", "last_name": "رضایی", "phone": ""},
            record_data={
                "insurance_type_id": self.insurance_type.pk,
                "insurance_company_id": company.pk,
                "insurance_date": today_tehran(),
                "amount_rial": 100_000_000,
                "payment_method": "cash",
                "advance_rial": 0,
                "cash_confirmed": True,
                "advance_confirmed": False,
                "description": "",
            },
            installments=[], cheques=[], guarantees=[],
            idempotency_key=f"approval-record-{self._testMethodName}",
        )
        self.installment = Installment.objects.create(
            insurance_record=self.record, sequence=1, amount_rial=50_000_000,
            due_date=today_tehran() - datetime.timedelta(days=1),
        )
        self.payment = InstallmentPayment.objects.create(
            installment=self.installment, amount_rial=50_000_000, paid_at=today_tehran(),
            registered_by=self.employee, idempotency_key=f"initial-payment-{self._testMethodName}",
        )
        self.cheque = Cheque.objects.create(
            insurance_record=self.record, sequence=1, amount_rial=10_000_000,
            received_date=today_tehran(), due_date=today_tehran() + datetime.timedelta(days=10),
        )
        self.guarantee = Guarantee.objects.create(
            insurance_record=self.record, sequence=1, guarantee_type=Guarantee.TYPE_PROMISSORY,
            amount_rial=20_000_000, received_date=today_tehran(), issuer_name="علی رضایی",
        )

    def _approve(self, approval):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("approval_approve", args=[approval.pk]))
        self.assertRedirects(response, reverse("approval_inbox"))
        approval.refresh_from_db()
        self.assertEqual(approval.status, ApprovalRequest.STATUS_APPROVED)

    def test_employee_cancellation_waits_for_manager_approval(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse("record_cancel", args=[self.record.pk]), {
            "reason": "اصلاح اشتباه", "idempotency_key": "cancel-request-1",
        })
        self.assertRedirects(response, reverse("record_detail", args=[self.record.pk]))
        self.record.refresh_from_db()
        self.assertEqual(self.record.status, InsuranceRecord.STATUS_CONFIRMED)
        approval = ApprovalRequest.objects.get(action=ApprovalRequest.ACTION_RECORD_CANCEL)
        self.client.force_login(self.manager)
        inbox = self.client.get(reverse("approval_inbox"))
        self.assertContains(inbox, "علت درخواست کارمند")
        self.assertContains(inbox, "اصلاح اشتباه")
        self._approve(approval)
        self.record.refresh_from_db()
        self.assertEqual(self.record.status, InsuranceRecord.STATUS_CANCELLED)

    def test_employee_cannot_request_payment_reversal_without_reason(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse("payment_reverse", args=[self.payment.pk]), {
            "amount_rial": "10000000", "paid_at": "1404/01/01", "idempotency_key": "reverse-no-reason",
        })
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ApprovalRequest.objects.filter(idempotency_key="reverse-no-reason").exists())

    def test_employee_payment_reversal_waits_for_manager_approval(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse("payment_reverse", args=[self.payment.pk]), {
            "amount_rial": "10000000", "paid_at": "1404/01/01", "description": "پرداخت اشتباه ثبت شده",
            "idempotency_key": "reverse-request-1",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["pending_approval"])
        self.assertEqual(self.installment.paid_rial, 50_000_000)
        approval = ApprovalRequest.objects.get(action=ApprovalRequest.ACTION_PAYMENT_REVERSAL)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("approval_inbox")), "پرداخت اشتباه ثبت شده")
        self._approve(approval)
        self.installment.refresh_from_db()
        self.assertEqual(self.installment.paid_rial, 40_000_000)

    def test_employee_cannot_send_status_request_without_reason(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse("cheque_status", args=[self.cheque.pk]), {
            "new_status": Cheque.STATUS_CLEARED, "idempotency_key": "cheque-no-reason",
        })
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ApprovalRequest.objects.filter(idempotency_key="cheque-no-reason").exists())

    def test_employee_cheque_status_waits_for_manager_approval(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse("cheque_status", args=[self.cheque.pk]), {
            "new_status": Cheque.STATUS_CLEARED, "description": "بانک وصول چک را تأیید کرده است",
            "idempotency_key": "cheque-request-1",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["pending_approval"])
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("approval_inbox")), "بانک وصول چک را تأیید کرده است")
        self.cheque.refresh_from_db()
        self.assertEqual(self.cheque.status, Cheque.STATUS_PENDING)
        approval = ApprovalRequest.objects.get(action=ApprovalRequest.ACTION_CHEQUE_STATUS)
        self._approve(approval)
        self.cheque.refresh_from_db()
        self.assertEqual(self.cheque.status, Cheque.STATUS_CLEARED)
        self.assertEqual(self.cheque.events.get().actor, self.manager)

    def test_employee_guarantee_status_waits_for_manager_approval(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse("guarantee_status", args=[self.guarantee.pk]), {
            "new_status": Guarantee.STATUS_RETURNED, "effective_at": "1404/01/01",
            "description": "تعهدات بیمه‌گذار تسویه شده است", "idempotency_key": "guarantee-request-1",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["pending_approval"])
        self.guarantee.refresh_from_db()
        self.assertEqual(self.guarantee.status, Guarantee.STATUS_HELD)
        approval = ApprovalRequest.objects.get(action=ApprovalRequest.ACTION_GUARANTEE_STATUS)
        self._approve(approval)
        self.guarantee.refresh_from_db()
        self.assertEqual(self.guarantee.status, Guarantee.STATUS_RETURNED)
        self.assertIsNotNone(self.guarantee.returned_date)

    def test_reject_does_not_mutate_target_and_inbox_is_manager_only(self):
        self.client.force_login(self.employee)
        self.client.post(reverse("cheque_status", args=[self.cheque.pk]), {
            "new_status": Cheque.STATUS_BOUNCED, "description": "گواهی برگشت بانک پیوست شده",
            "idempotency_key": "cheque-reject-1",
        })
        approval = ApprovalRequest.objects.get(action=ApprovalRequest.ACTION_CHEQUE_STATUS)
        self.assertEqual(self.client.get(reverse("approval_inbox")).status_code, 403)
        self.client.force_login(self.manager)
        response = self.client.post(reverse("approval_reject", args=[approval.pk]), {"review_note": "مدرک کافی نیست"})
        self.assertRedirects(response, reverse("approval_inbox"))
        approval.refresh_from_db()
        self.cheque.refresh_from_db()
        self.assertEqual(approval.status, ApprovalRequest.STATUS_REJECTED)
        self.assertEqual(self.cheque.status, Cheque.STATUS_PENDING)
