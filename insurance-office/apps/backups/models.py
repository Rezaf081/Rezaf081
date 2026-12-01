"""تنظیمات و تاریخچه پشتیبان‌گیری SQLite."""
from django.conf import settings
from django.db import models


class BackupSettings(models.Model):
    """تنظیمات singleton پشتیبان‌گیری."""

    auto_enabled = models.BooleanField("بکاپ خودکار فعال", default=True)
    interval_hours = models.PositiveIntegerField("فاصله (ساعت)", default=24)
    start_time = models.CharField("ساعت شروع", max_length=5, default="03:00")
    retention_days = models.PositiveIntegerField("مدت نگهداری (روز)", default=30)
    timezone = models.CharField("منطقه زمانی", max_length=50, default="Asia/Tehran")
    schedule_anchor_at = models.DateTimeField("مبنای زمان‌بندی", null=True, blank=True)
    next_run_at = models.DateTimeField("اجرای بعدی", null=True, blank=True)
    last_success_at = models.DateTimeField("آخرین موفقیت", null=True, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name="backup_settings_updates", null=True, verbose_name="آخرین ویرایشگر"
    )
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        verbose_name = "تنظیمات پشتیبان‌گیری"
        verbose_name_plural = "تنظیمات پشتیبان‌گیری"

    def __str__(self):
        return "تنظیمات پشتیبان‌گیری"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class BackupHistory(models.Model):
    STATUS_QUEUED = "queued"
    STATUS_RUNNING = "running"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUSES = [
        (STATUS_QUEUED, "در صف"),
        (STATUS_RUNNING, "در حال اجرا"),
        (STATUS_SUCCESS, "موفق"),
        (STATUS_FAILED, "ناموفق"),
    ]
    TYPE_AUTO = "auto"
    TYPE_MANUAL = "manual"
    TYPES = [(TYPE_AUTO, "خودکار"), (TYPE_MANUAL, "دستی")]

    job_id = models.CharField("شناسه job", max_length=64, unique=True)
    schedule_slot = models.CharField("slot زمان‌بندی", max_length=40, blank=True)
    backup_type = models.CharField("نوع", max_length=10, choices=TYPES, default=TYPE_MANUAL)
    status = models.CharField("وضعیت", max_length=20, choices=STATUSES, default=STATUS_QUEUED)
    remote_status = models.CharField("وضعیت مقصد خارجی", max_length=30, blank=True)
    filename = models.CharField("نام فایل", max_length=200, blank=True)
    storage_key = models.CharField("کلید ذخیره‌سازی", max_length=300, blank=True)
    file_size = models.BigIntegerField("حجم (بایت)", null=True, blank=True)
    checksum = models.CharField("SHA-256", max_length=64, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name="backup_jobs", null=True, verbose_name="درخواست‌کننده"
    )
    started_at = models.DateTimeField("شروع", null=True, blank=True)
    completed_at = models.DateTimeField("پایان", null=True, blank=True)
    error_code = models.CharField("کد خطا", max_length=60, blank=True)
    error_summary = models.TextField("خلاصه خطا", blank=True)
    retry_count = models.PositiveIntegerField("تعداد تلاش", default=0)

    class Meta:
        verbose_name = "تاریخچه پشتیبان‌گیری"
        verbose_name_plural = "تاریخچه پشتیبان‌گیری"
        ordering = ["-started_at"]
        permissions = [
            ("can_manage_backups", "مدیریت پشتیبان‌گیری"),
            ("can_restore_backup", "بازیابی پشتیبان"),
        ]

    def __str__(self):
        return f"{self.job_id} — {self.get_status_display()}"
