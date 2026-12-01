"""
ایجاد داده‌های اولیه تکرارپذیر: نقش‌ها و مجوزها، شش گروه بیمه و انواع،
شرکت‌های نمونه و تنظیمات دفتر. هیچ کاربر/رمز پیش‌فرضی ایجاد نمی‌شود.
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core.models import OfficeSettings
from apps.insurance.models import InsuranceCompany, InsuranceGroup, InsuranceType

GROUPS = [
    ("100", "وسایل نقلیه", [
        ("100-01", "شخص ثالث"), ("100-02", "بدنه خودرو"),
        ("100-03", "شخص ثالث موتورسیکلت"), ("100-04", "حوادث راننده"),
    ]),
    ("200", "اموال", [
        ("200-01", "آتش‌سوزی مسکونی"), ("200-02", "آتش‌سوزی تجاری"),
        ("200-03", "آتش‌سوزی صنعتی"), ("200-04", "سرقت"),
    ]),
    ("300", "اشخاص", [
        ("300-01", "عمر و سرمایه‌گذاری"), ("300-02", "درمان تکمیلی"),
        ("300-03", "حوادث انفرادی"), ("300-04", "حوادث گروهی"), ("300-05", "مسافرتی"),
    ]),
    ("400", "مسئولیت", [
        ("400-01", "مسئولیت کارفرما"), ("400-02", "مسئولیت حرفه‌ای"),
        ("400-03", "مسئولیت پزشکان"), ("400-04", "مسئولیت عمومی"),
    ]),
    ("500", "حمل‌ونقل", [
        ("500-01", "باربری داخلی"), ("500-02", "باربری وارداتی"), ("500-03", "باربری صادراتی"),
    ]),
    ("600", "تخصصی", [
        ("600-01", "مهندسی"), ("600-02", "تجهیزات الکترونیکی"),
        ("600-03", "شکست ماشین‌آلات"), ("600-04", "کشاورزی"),
    ]),
]

COMPANIES = ["بیمه ایران"]

# نقش -> فهرست مجوزها (app_label.codename)
ROLE_PERMISSIONS = {
    "مدیر دفتر": [
        "accounts.can_manage_users",
        "customers.can_edit_customer",
        "insurance.can_create_record",
        "insurance.can_cancel_record",
        "commitments.can_record_payment",
        "commitments.can_reverse_payment",
        "commitments.can_change_cheque_status",
        "guarantees.can_change_guarantee_status",
        "reports.can_print_receipt",
        "backups.can_manage_backups",
        "backups.can_restore_backup",
    ],
    "کارمند": [
        "customers.can_edit_customer",
        "insurance.can_create_record",
        "insurance.can_cancel_record",
        "commitments.can_record_payment",
        "commitments.can_reverse_payment",
        "commitments.can_change_cheque_status",
        "guarantees.can_change_guarantee_status",
        "reports.can_print_receipt",
    ],
    "مشاهده‌گر": [],
}


class Command(BaseCommand):
    help = "ایجاد داده‌های اولیه (نقش‌ها، گروه‌ها/انواع بیمه، شرکت‌ها، تنظیمات دفتر)"

    @transaction.atomic
    def handle(self, *args, **options):
        # --- نقش‌ها و مجوزها ---
        for role_name, perm_codes in ROLE_PERMISSIONS.items():
            group, _ = Group.objects.get_or_create(name=role_name)
            perms = []
            for code in perm_codes:
                app_label, codename = code.split(".")
                perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
                if perm:
                    perms.append(perm)
            group.permissions.set(perms)
            self.stdout.write(f"نقش «{role_name}» آماده شد ({len(perms)} مجوز).")

        # --- گروه‌ها و انواع بیمه ---
        for order, (gcode, gname, types) in enumerate(GROUPS, start=1):
            group, _ = InsuranceGroup.objects.get_or_create(code=gcode, defaults={"name": gname, "sort_order": order})
            for tcode, tname in types:
                InsuranceType.objects.get_or_create(code=tcode, defaults={"group": group, "name": tname})
        self.stdout.write(f"گروه‌ها و انواع بیمه ایجاد شدند ({InsuranceType.objects.count()} نوع).")

        # --- شرکت بیمه: در این دفتر فقط بیمه ایران برای ثبت‌های جدید فعال است.
        # رکوردهای تاریخی حذف نمی‌شوند؛ سایر شرکت‌های seed قبلی غیرفعال می‌شوند.
        iran, _ = InsuranceCompany.objects.get_or_create(name="بیمه ایران")
        if not iran.is_active:
            iran.is_active = True
            iran.save(update_fields=["is_active"])
        InsuranceCompany.objects.exclude(pk=iran.pk).update(is_active=False)
        self.stdout.write("شرکت فعال برای ثبت جدید: بیمه ایران (سایر شرکت‌ها غیرفعال هستند).")

        office = OfficeSettings.get_solo()
        # Set the representative branding only when the office still has a generic default.
        if office.name.strip() in ("", "دفتر بیمه", "سامانه دفاتر بیمه"):
            office.name = "نمایندگی بیمه ایران — آقای حسینی"
            office.save(update_fields=["name", "updated_at"])
        self.stdout.write(f"نام دفتر: {office.name}")
        self.stdout.write(self.style.SUCCESS("Seed اولیه با موفقیت انجام شد."))
