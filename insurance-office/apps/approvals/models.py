"""Requests for manager approval of sensitive employee actions."""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_approval_key():
    return uuid.uuid4().hex


class ApprovalRequest(models.Model):
    ACTION_RECORD_CANCEL = "record_cancel"
    ACTION_PAYMENT_REVERSAL = "payment_reversal"
    ACTION_CHEQUE_STATUS = "cheque_status"
    ACTION_GUARANTEE_STATUS = "guarantee_status"
    ACTIONS = [
        (ACTION_RECORD_CANCEL, "درخواست ابطال ثبت بیمه"),
        (ACTION_PAYMENT_REVERSAL, "درخواست برگشت پرداخت قسط"),
        (ACTION_CHEQUE_STATUS, "درخواست تغییر وضعیت چک"),
        (ACTION_GUARANTEE_STATUS, "درخواست تغییر وضعیت سفته/ضمانت"),
    ]

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUSES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأیید و اجرا شد"),
        (STATUS_REJECTED, "رد شد"),
    ]

    action = models.CharField("عملیات", max_length=32, choices=ACTIONS)
    target_id = models.PositiveBigIntegerField("شناسه مورد", db_index=True)
    payload = models.JSONField("اطلاعات درخواست", default=dict)
    summary = models.CharField("خلاصه", max_length=300)
    status = models.CharField("وضعیت", max_length=20, choices=STATUSES, default=STATUS_PENDING, db_index=True)
    idempotency_key = models.CharField("کلید یکتای درخواست", max_length=64, unique=True, default=generate_approval_key)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="approval_requests_created", verbose_name="درخواست‌کننده"
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="approval_requests_reviewed", null=True, blank=True,
        verbose_name="بررسی‌کننده",
    )
    review_note = models.CharField("یادداشت بررسی", max_length=300, blank=True)
    created_at = models.DateTimeField("زمان درخواست", auto_now_add=True)
    reviewed_at = models.DateTimeField("زمان بررسی", null=True, blank=True)

    class Meta:
        verbose_name = "درخواست تأیید"
        verbose_name_plural = "درخواست‌های تأیید"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self):
        return f"{self.get_action_display()} #{self.pk} — {self.get_status_display()}"

    def mark_reviewed(self, *, reviewer, status, note=""):
        self.status = status
        self.reviewed_by = reviewer
        self.review_note = (note or "").strip()[:300]
        self.reviewed_at = timezone.now()
