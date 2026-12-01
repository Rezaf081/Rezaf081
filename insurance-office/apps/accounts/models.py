"""کاربر سفارشی مبتنی بر AbstractUser — اطلاعات کارمند روی خود کاربر ذخیره می‌شود."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    phone = models.CharField("شماره تماس", max_length=20, blank=True)
    job_title = models.CharField("سمت", max_length=100, blank=True)

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"
        permissions = [
            ("can_manage_users", "مدیریت کاربران"),
        ]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def initials(self):
        name = self.display_name.strip()
        parts = name.split()
        if len(parts) >= 2:
            return parts[0][0] + parts[-1][0]
        return name[:1] if name else "؟"

    @property
    def role_label(self):
        """A safe header label; accounts without a Django Group must still render."""
        if self.job_title:
            return self.job_title
        group = self.groups.order_by("name").first()
        return group.name if group else "کارمند"
