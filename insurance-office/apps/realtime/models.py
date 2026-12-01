"""جدول رویداد پایدار برای SSE — payload حداقلی، بدون داده هویتی/مالی."""
from django.db import models


class SystemEvent(models.Model):
    event_type = models.CharField("نوع رویداد", max_length=60)
    entity_id = models.CharField("شناسه موجودیت", max_length=60, blank=True)
    scope = models.CharField("دامنه", max_length=40, default="all")
    created_at = models.DateTimeField("زمان", auto_now_add=True)

    class Meta:
        verbose_name = "رویداد سامانه"
        verbose_name_plural = "رویدادهای سامانه"
        ordering = ["id"]
        indexes = [models.Index(fields=["created_at"])]

    def __str__(self):
        return f"{self.id}:{self.event_type}"
