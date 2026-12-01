"""تست‌های کد ملی و یکتایی پرونده مشتری."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.core.utils import normalize_digits, validate_national_code
from apps.customers.models import Customer
from apps.insurance import services
from apps.insurance.models import InsuranceCompany, InsuranceGroup, InsuranceType

User = get_user_model()
VALID_CODE = "0013542419"
VALID_CODE_2 = "0499370899"


class NationalCodeTests(TestCase):
    def test_valid_codes(self):
        self.assertEqual(validate_national_code(VALID_CODE), VALID_CODE)
        self.assertEqual(validate_national_code(VALID_CODE_2), VALID_CODE_2)

    def test_persian_digits_normalized(self):
        self.assertEqual(validate_national_code("۰۰۱۳۵۴۲۴۱۹"), VALID_CODE)

    def test_invalid_check_digit(self):
        with self.assertRaises(ValidationError):
            validate_national_code("0013542410")

    def test_all_same_digits_rejected(self):
        with self.assertRaises(ValidationError):
            validate_national_code("1111111111")

    def test_wrong_length_rejected(self):
        with self.assertRaises(ValidationError):
            validate_national_code("12345")


class CustomerDedupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="pass12345")
        group = InsuranceGroup.objects.create(code="100", name="وسایل نقلیه")
        self.itype = InsuranceType.objects.create(group=group, code="100-01", name="شخص ثالث")
        self.company = InsuranceCompany.objects.create(name="بیمه ایران")

    def _create(self, idem):
        return services.create_record(
            user=self.user,
            customer_data={"national_code": VALID_CODE, "first_name": "علی", "last_name": "رضایی", "phone": "09120000000"},
            record_data={
                "insurance_type_id": self.itype.pk, "insurance_company_id": self.company.pk,
                "insurance_date": __import__("datetime").date(2025, 1, 1),
                "amount_rial": 100_000_000, "payment_method": "cash", "advance_rial": 0,
                "cash_confirmed": True, "advance_confirmed": False, "description": "",
            },
            installments=[], cheques=[], guarantees=[], idempotency_key=idem,
        )

    def test_same_national_code_one_customer_without_identity_overwrite(self):
        r1, _ = self._create("idem-1")
        r2, _ = services.create_record(
            user=self.user,
            customer_data={"national_code": VALID_CODE, "first_name": "نام متفاوت", "last_name": "نام دیگر", "phone": "09129999999"},
            record_data={
                "insurance_type_id": self.itype.pk, "insurance_company_id": self.company.pk,
                "insurance_date": __import__("datetime").date(2025, 1, 1), "amount_rial": 100_000_000,
                "payment_method": "cash", "advance_rial": 0, "cash_confirmed": True,
                "advance_confirmed": False, "description": "",
            },
            installments=[], cheques=[], guarantees=[], idempotency_key="idem-2",
        )
        self.assertEqual(r1.customer_id, r2.customer_id)
        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(r1.customer.records.count(), 2)
        r1.customer.refresh_from_db()
        self.assertEqual(r1.customer.first_name, "علی")
        self.assertEqual(r1.customer.phone, "09120000000")

    def test_leading_zero_preserved(self):
        r1, _ = self._create("idem-3")
        self.assertEqual(r1.customer.national_code, VALID_CODE)
        self.assertTrue(r1.customer.national_code.startswith("00"))


class CustomerLiveLookupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="lookup", password="pass12345")
        from django.contrib.auth.models import Permission
        self.user.user_permissions.add(Permission.objects.get(content_type__app_label="insurance", codename="can_create_record"))
        self.customer = Customer.objects.create(
            national_code=VALID_CODE, first_name="علی", last_name="رضایی", phone="09120000000"
        )
        self.client.force_login(self.user)

    def test_prefix_suggest_returns_masked_code_and_detail_url(self):
        from django.urls import reverse
        response = self.client.post(reverse("customer_lookup_suggest"), {"national_code": "۰۰۱۳"})
        self.assertEqual(response.status_code, 200)
        result = response.json()["results"][0]
        self.assertEqual(result["name"], "علی رضایی")
        self.assertEqual(result["masked_code"], "••••••2419")
        self.assertEqual(result["url"], f"/app/customers/{self.customer.pk}/")
        self.assertNotIn(VALID_CODE, response.content.decode())

    def test_exact_unknown_valid_code_offers_register_without_url_data(self):
        from django.urls import reverse
        response = self.client.post(reverse("customer_lookup_suggest"), {"national_code": VALID_CODE_2})
        self.assertTrue(response.json()["can_register"])
        prepare = self.client.post(reverse("customer_prepare_new_record"), {"national_code": VALID_CODE_2})
        self.assertEqual(prepare.status_code, 302)
        self.assertEqual(prepare.url, reverse("insurance_new"))
        self.assertNotIn(VALID_CODE_2, prepare.url)
        form = self.client.get(reverse("insurance_new"))
        self.assertContains(form, VALID_CODE_2)

    def test_exact_invalid_code_is_rejected(self):
        from django.urls import reverse
        response = self.client.post(reverse("customer_lookup_suggest"), {"national_code": "0013542410"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("معتبر نیست", response.json()["error"])
