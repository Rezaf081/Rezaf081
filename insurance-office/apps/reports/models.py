"""رسید ثبت بیمه با snapshot تغییرناپذیر در زمان صدور."""
from django.conf import settings
from django.db import models


class Receipt(models.Model):
    insurance_record = models.ForeignKey(
        "insurance.InsuranceRecord", on_delete=models.CASCADE, related_name="receipts", verbose_name="ثبت بیمه"
    )
    receipt_number = models.CharField("شماره رسید", max_length=30, unique=True)
    version = models.PositiveIntegerField("نسخه رسید")
    previous_receipt = models.ForeignKey(
        "self", on_delete=models.PROTECT, related_name="next_versions", null=True, blank=True, verbose_name="رسید قبلی"
    )
    snapshot = models.JSONField("snapshot داده‌ها در زمان صدور", default=dict)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_receipts", verbose_name="صادرکننده")
    issued_at = models.DateTimeField("تاریخ صدور", auto_now_add=True)

    class Meta:
        verbose_name = "رسید"
        verbose_name_plural = "رسیدها"
        unique_together = ("insurance_record", "version")
        ordering = ["-issued_at"]
        permissions = [
            ("can_print_receipt", "چاپ رسید"),
        ]

    def __str__(self):
        return self.receipt_number
