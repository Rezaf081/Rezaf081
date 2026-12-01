"""بیمه‌گذار: یک پرونده یکتا برای هر کد ملی."""
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.utils import validate_national_code


def national_code_validator(value):
    validate_national_code(value)


class Customer(models.Model):
    national_code = models.CharField(
        "کد ملی", max_length=10, unique=True, db_index=True,
        validators=[national_code_validator],
    )
    first_name = models.CharField("نام", max_length=100)
    last_name = models.CharField("نام خانوادگی", max_length=100)
    phone = models.CharField("شماره همراه", max_length=20, blank=True)
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        verbose_name = "بیمه‌گذار"
        verbose_name_plural = "بیمه‌گذاران"
        permissions = [
            ("can_edit_customer", "ویرایش اطلاعات هویتی بیمه‌گذار"),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.national_code})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def clean(self):
        super().clean()
        self.national_code = validate_national_code(self.national_code)
        if self.phone:
            phone = self.phone.strip()
            if not phone.isdigit() or not (10 <= len(phone) <= 11):
                raise ValidationError({"phone": "شماره تماس معتبر نیست."})
            self.phone = phone
