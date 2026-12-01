"""سفته و چک ضمانت — مستقل از روش پرداخت و خارج از جمع مبلغ بیمه."""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Guarantee(models.Model):
    TYPE_PROMISSORY = "promissory_note"
    TYPE_CHEQUE = "guarantee_cheque"
    TYPES = [
        (TYPE_PROMISSORY, "سفته"),
        (TYPE_CHEQUE, "چک ضمانت"),
    ]
    STATUS_HELD = "held"
    STATUS_RETURNED = "returned"
    STATUS_ENFORCED = "enforced"
    STATUS_VOID = "void"
    STATUSES = [
        (STATUS_HELD, "نزد دفتر"),
        (STATUS_RETURNED, "مستردشده"),
        (STATUS_ENFORCED, "به اجرا گذاشته‌شده"),
        (STATUS_VOID, "ابطال‌شده"),
    ]

    insurance_record = models.ForeignKey(
        "insurance.InsuranceRecord", on_delete=models.CASCADE, related_name="guarantees", verbose_name="ثبت بیمه"
    )
    sequence = models.PositiveIntegerField("شماره ردیف")
    guarantee_type = models.CharField("نوع ضمانت", max_length=30, choices=TYPES)
    serial_number = models.CharField("شماره سریال/شناسه", max_length=50, blank=True)
    amount_rial = models.BigIntegerField("مبلغ ضمانت (ریال)", validators=[MinValueValidator(1)])
    received_date = models.DateField("تاریخ دریافت")
    returned_date = models.DateField("تاریخ استرداد", null=True, blank=True)
    issuer_name = models.CharField("نام صادرکننده", max_length=150, blank=True)
    status = models.CharField("وضعیت", max_length=20, choices=STATUSES, default=STATUS_HELD)
    description = models.TextField("توضیحات", blank=True)
    version = models.PositiveIntegerField("نسخه", default=1)
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        verbose_name = "ضمانت"
        verbose_name_plural = "ضمانت‌ها"
        unique_together = ("insurance_record", "sequence")
        ordering = ["sequence"]
        indexes = [models.Index(fields=["status", "received_date"])]
        permissions = [
            ("can_change_guarantee_status", "تغییر وضعیت ضمانت"),
        ]

    def __str__(self):
        return f"{self.get_guarantee_type_display()} {self.sequence} — {self.amount_rial}"


class GuaranteeEvent(models.Model):
    guarantee = models.ForeignKey(Guarantee, on_delete=models.CASCADE, related_name="events", verbose_name="ضمانت")
    previous_status = models.CharField("وضعیت قبلی", max_length=20)
    new_status = models.CharField("وضعیت جدید", max_length=20)
    effective_at = models.DateTimeField("تاریخ اثر")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="guarantee_events", verbose_name="کنشگر")
    description = models.TextField("توضیحات", blank=True)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "رویداد ضمانت"
        verbose_name_plural = "رویدادهای ضمانت"
        ordering = ["created_at"]
