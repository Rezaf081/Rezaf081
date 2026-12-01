"""
اقساط، پرداخت‌ها (با برگشت)، چک‌ها و تاریخچه وضعیت چک.
وضعیت معوق از داده‌های اصلی مشتق می‌شود؛ ستون دستی برای آن وجود ندارد.
"""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.utils import today_tehran


class Installment(models.Model):
    insurance_record = models.ForeignKey(
        "insurance.InsuranceRecord", on_delete=models.CASCADE, related_name="installments", verbose_name="ثبت بیمه"
    )
    sequence = models.PositiveIntegerField("شماره قسط")
    amount_rial = models.BigIntegerField("مبلغ قسط (ریال)", validators=[MinValueValidator(1)])
    due_date = models.DateField("تاریخ سررسید")
    description = models.CharField("توضیح", max_length=200, blank=True)
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)

    class Meta:
        verbose_name = "قسط"
        verbose_name_plural = "اقساط"
        unique_together = ("insurance_record", "sequence")
        ordering = ["sequence"]
        indexes = [models.Index(fields=["due_date", "insurance_record"])]

    def __str__(self):
        return f"قسط {self.sequence} — {self.insurance_record.customer.full_name}"

    @property
    def paid_rial(self):
        """خالص پرداخت‌شده (پرداخت − برگشت)؛ در کوئری با annotation پر می‌شود."""
        if hasattr(self, "paid_rial_calc"):
            return self.paid_rial_calc
        if hasattr(self, "_paid_rial"):
            return self._paid_rial
        payments = self.payments.filter(kind=InstallmentPayment.KIND_PAYMENT).aggregate(s=models.Sum("amount_rial"))["s"] or 0
        reversals = self.payments.filter(kind=InstallmentPayment.KIND_REVERSAL).aggregate(s=models.Sum("amount_rial"))["s"] or 0
        return payments - reversals

    @property
    def remaining_rial(self):
        return self.amount_rial - self.paid_rial

    def is_overdue(self, today=None):
        today = today or today_tehran()
        return self.remaining_rial > 0 and self.due_date < today

    def status_label(self, today=None):
        today = today or today_tehran()
        remaining = self.remaining_rial
        paid = self.paid_rial
        if remaining <= 0:
            return ("پرداخت‌شده", "ok")
        if self.due_date < today:
            return ("معوق", "danger")
        if paid > 0:
            return ("پرداخت جزئی", "warn")
        return ("در انتظار پرداخت", "muted")

    def days_overdue(self, today=None):
        today = today or today_tehran()
        if self.is_overdue(today):
            return (today - self.due_date).days
        return 0


class InstallmentPayment(models.Model):
    KIND_PAYMENT = "payment"
    KIND_REVERSAL = "reversal"
    KINDS = [(KIND_PAYMENT, "پرداخت"), (KIND_REVERSAL, "برگشت")]

    installment = models.ForeignKey(Installment, on_delete=models.CASCADE, related_name="payments", verbose_name="قسط")
    kind = models.CharField("نوع", max_length=20, choices=KINDS, default=KIND_PAYMENT)
    original_payment = models.ForeignKey(
        "self", on_delete=models.PROTECT, related_name="reversals", null=True, blank=True, verbose_name="پرداخت اصلی"
    )
    amount_rial = models.BigIntegerField("مبلغ (ریال)", validators=[MinValueValidator(1)])
    paid_at = models.DateField("تاریخ پرداخت")
    reference_number = models.CharField("شماره مرجع", max_length=50, blank=True)
    description = models.TextField("توضیحات", blank=True)
    registered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="registered_payments", verbose_name="ثبت‌کننده")
    idempotency_key = models.CharField("کلید عملیات", max_length=64, unique=True)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "پرداخت قسط"
        verbose_name_plural = "پرداخت‌های اقساط"
        ordering = ["created_at"]
        permissions = [
            ("can_record_payment", "ثبت پرداخت قسط"),
            ("can_reverse_payment", "برگشت پرداخت"),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} {self.amount_rial} — قسط {self.installment_id}"


class Cheque(models.Model):
    STATUS_PENDING = "pending"
    STATUS_CLEARED = "cleared"
    STATUS_BOUNCED = "bounced"
    STATUS_RETURNED = "returned"
    STATUS_VOID = "void"
    STATUSES = [
        (STATUS_PENDING, "در انتظار وصول"),
        (STATUS_CLEARED, "وصول‌شده"),
        (STATUS_BOUNCED, "برگشتی"),
        (STATUS_RETURNED, "مستردشده"),
        (STATUS_VOID, "ابطال‌شده"),
    ]

    insurance_record = models.ForeignKey(
        "insurance.InsuranceRecord", on_delete=models.CASCADE, related_name="cheques", verbose_name="ثبت بیمه"
    )
    sequence = models.PositiveIntegerField("شماره ردیف")
    sayad_id = models.CharField("شناسه صیادی", max_length=16, blank=True)
    serial_number = models.CharField("شماره سریال", max_length=50, blank=True)
    bank_name = models.CharField("نام بانک", max_length=100, blank=True)
    issuer_name = models.CharField("نام صادرکننده", max_length=150, blank=True)
    amount_rial = models.BigIntegerField("مبلغ (ریال)", validators=[MinValueValidator(1)])
    received_date = models.DateField("تاریخ دریافت")
    due_date = models.DateField("تاریخ سررسید")
    status = models.CharField("وضعیت", max_length=20, choices=STATUSES, default=STATUS_PENDING)
    replaces = models.ForeignKey("self", on_delete=models.SET_NULL, related_name="replaced_by", null=True, blank=True, verbose_name="جایگزین چک")
    description = models.TextField("توضیحات", blank=True)
    version = models.PositiveIntegerField("نسخه", default=1)
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        verbose_name = "چک"
        verbose_name_plural = "چک‌ها"
        unique_together = ("insurance_record", "sequence")
        ordering = ["sequence"]
        indexes = [models.Index(fields=["status", "due_date"])]
        permissions = [
            ("can_change_cheque_status", "تغییر وضعیت چک"),
        ]

    def __str__(self):
        return f"چک {self.sequence} — {self.bank_name}"

    def is_overdue(self, today=None):
        today = today or today_tehran()
        return self.status == self.STATUS_PENDING and self.due_date < today


class ChequeEvent(models.Model):
    cheque = models.ForeignKey(Cheque, on_delete=models.CASCADE, related_name="events", verbose_name="چک")
    previous_status = models.CharField("وضعیت قبلی", max_length=20)
    new_status = models.CharField("وضعیت جدید", max_length=20)
    effective_at = models.DateTimeField("تاریخ اثر")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cheque_events", verbose_name="کنشگر")
    description = models.TextField("توضیحات", blank=True)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "رویداد چک"
        verbose_name_plural = "رویدادهای چک"
        ordering = ["created_at"]
