"""لاگ حسابرسی عملیات حساس — بدون رمز، توکن یا داده حساس غیرضروری."""
from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name="audit_logs", null=True, verbose_name="کنشگر"
    )
    action = models.CharField("کنش", max_length=80)
    entity_type = models.CharField("نوع موجودیت", max_length=60)
    entity_id = models.CharField("شناسه موجودیت", max_length=60, blank=True)
    change_summary = models.TextField("خلاصه تغییر", blank=True)
    request_id = models.CharField("شناسه درخواست", max_length=40, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True)

    class Meta:
        verbose_name = "لاگ حسابرسی"
        verbose_name_plural = "لاگ‌های حسابرسی"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["entity_type", "entity_id"])]

    def __str__(self):
        return f"{self.action} — {self.entity_type}:{self.entity_id}"
