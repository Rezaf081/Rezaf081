"""مدل‌های هسته: تنظیمات دفتر (تک‌رکوردی)."""
from django.db import models


class OfficeSettings(models.Model):
    """تنظیمات دفتر بیمه — فقط یک رکورد (pk=1) مجاز است."""

    name = models.CharField("نام دفتر", max_length=200, default="دفتر بیمه")
    phone = models.CharField("تلفن دفتر", max_length=30, blank=True)
    address = models.CharField("نشانی دفتر", max_length=300, blank=True)
    timezone = models.CharField("منطقه زمانی", max_length=50, default="Asia/Tehran")
    print_footer = models.CharField("متن پایین رسید چاپی", max_length=300, blank=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        verbose_name = "تنظیمات دفتر"
        verbose_name_plural = "تنظیمات دفتر"

    def __str__(self):
        return self.name

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
