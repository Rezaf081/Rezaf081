"""
مدل‌های بیمه: گروه، نوع، schema، شرکت و ثبت بیمه.
مبالغ به ریال (عدد صحیح) ذخیره می‌شوند؛ نمایش و ورود به ریال است.
"""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class InsuranceGroup(models.Model):
    code = models.CharField("کد", max_length=10, unique=True)
    name = models.CharField("نام گروه", max_length=100)
    sort_order = models.PositiveIntegerField("ترتیب نمایش", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "گروه بیمه"
        verbose_name_plural = "گروه‌های بیمه"
        ordering = ["sort_order", "code"]

    def __str__(self):
        return self.name


class InsuranceType(models.Model):
    group = models.ForeignKey(InsuranceGroup, on_delete=models.PROTECT, related_name="types", verbose_name="گروه")
    code = models.CharField("کد", max_length=20, unique=True)
    name = models.CharField("نام نوع بیمه", max_length=150)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "نوع بیمه"
        verbose_name_plural = "انواع بیمه"
        ordering = ["group__sort_order", "name"]

    def __str__(self):
        return f"{self.group.name} — {self.name}"


class InsuranceSchema(models.Model):
    """نسخه‌بندی‌شده فیلدهای اختصاصی هر نوع بیمه؛ نسخه استفاده‌شده هرگز تغییر نمی‌کند."""

    insurance_type = models.ForeignKey(InsuranceType, on_delete=models.PROTECT, related_name="schemas", verbose_name="نوع بیمه")
    version = models.PositiveIntegerField("نسخه")
    field_schema = models.JSONField("تعریف فیلدها", default=list)

    class Meta:
        verbose_name = "schema بیمه"
        verbose_name_plural = "schemaهای بیمه"
        unique_together = ("insurance_type", "version")

    def __str__(self):
        return f"{self.insurance_type.name} v{self.version}"


class InsuranceCompany(models.Model):
    name = models.CharField("نام شرکت", max_length=150, unique=True)
    code = models.CharField("کد", max_length=30, blank=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "شرکت بیمه"
        verbose_name_plural = "شرکت‌های بیمه"
        ordering = ["name"]

    def __str__(self):
        return self.name


class InsuranceRecord(models.Model):
    PAYMENT_CASH = "cash"
    PAYMENT_INSTALLMENT = "installment"
    PAYMENT_CHEQUE = "cheque"
    PAYMENT_METHODS = [
        (PAYMENT_CASH, "نقدی"),
        (PAYMENT_INSTALLMENT, "قسطی"),
        (PAYMENT_CHEQUE, "چک"),
    ]
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUSES = [
        (STATUS_CONFIRMED, "قطعی"),
        (STATUS_CANCELLED, "ابطال‌شده"),
    ]

    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="records", verbose_name="بیمه‌گذار")
    insurance_type = models.ForeignKey(InsuranceType, on_delete=models.PROTECT, related_name="records", verbose_name="نوع بیمه")
    schema = models.ForeignKey(InsuranceSchema, on_delete=models.PROTECT, related_name="records", null=True, blank=True, verbose_name="schema")
    insurance_company = models.ForeignKey(InsuranceCompany, on_delete=models.PROTECT, related_name="records", null=True, blank=True, verbose_name="شرکت بیمه")
    idempotency_key = models.CharField("کلید idempotency", max_length=64, unique=True)
    request_digest = models.CharField("خلاصه درخواست", max_length=64, blank=True)
    policy_number = models.CharField("شماره بیمه‌نامه", max_length=50, blank=True)
    insurance_details = models.JSONField("اطلاعات اختصاصی", default=dict)
    insurance_date = models.DateField("تاریخ بیمه")
    amount_rial = models.BigIntegerField("مبلغ کل (ریال)", validators=[MinValueValidator(1)])
    payment_method = models.CharField("روش پرداخت", max_length=20, choices=PAYMENT_METHODS)
    advance_rial = models.BigIntegerField("پیش‌پرداخت (ریال)", default=0, validators=[MinValueValidator(0)])
    cash_received_at = models.DateTimeField("زمان تأیید دریافت نقدی", null=True, blank=True)
    advance_received_at = models.DateTimeField("زمان تأیید دریافت پیش‌پرداخت", null=True, blank=True)
    description = models.TextField("توضیحات", blank=True)
    status = models.CharField("وضعیت", max_length=20, choices=STATUSES, default=STATUS_CONFIRMED)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_records", verbose_name="ثبت‌کننده")
    version = models.PositiveIntegerField("نسخه", default=1)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        verbose_name = "ثبت بیمه"
        verbose_name_plural = "ثبت‌های بیمه"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(check=models.Q(amount_rial__gt=0), name="record_amount_positive"),
            models.CheckConstraint(check=models.Q(advance_rial__gte=0), name="record_advance_nonnegative"),
            models.CheckConstraint(check=models.Q(advance_rial__lte=models.F("amount_rial")), name="record_advance_lte_amount"),
        ]
        permissions = [
            ("can_create_record", "ثبت بیمه جدید"),
            ("can_cancel_record", "ابطال ثبت قطعی"),
        ]

    def __str__(self):
        return f"{self.customer.full_name} — {self.insurance_type.name}"

    @property
    def payment_method_display(self):
        return dict(self.PAYMENT_METHODS).get(self.payment_method, self.payment_method)
