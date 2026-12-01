"""
ابزارهای مشترک: ارقام فارسی، تاریخ شمسی، پول ریالی، تاریخ تهران.
"""
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import jdatetime
from django.utils import timezone

FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_TO_FA = str.maketrans("0123456789", FA_DIGITS)
_TO_EN = str.maketrans(FA_DIGITS + AR_DIGITS, "0123456789" * 2)
TEHRAN_TZ = ZoneInfo("Asia/Tehran")


def normalize_digits(value) -> str:
    """تبدیل ارقام فارسی/عربی به انگلیسی و حذف جداکننده‌های هزارگان."""
    if value is None:
        return ""
    s = str(value).translate(_TO_EN)
    s = s.replace("٬", "").replace(",", "").replace(" ", "").replace("‌", "")
    return s.strip()


def to_fa(value) -> str:
    """تبدیل ارقام انگلیسی به فارسی برای نمایش."""
    return str(value).translate(_TO_FA)


def format_number(value) -> str:
    """عدد با جداکننده هزارگان و ارقام فارسی."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return "۰"
    return to_fa(f"{n:,}")


def format_rial(rial) -> str:
    """نمایش مبلغ ذخیره‌شده به‌صورت ریال صحیح."""
    try:
        value = int(rial)
    except (TypeError, ValueError):
        value = 0
    return f"{format_number(value)} ریال"


def parse_money_rial(value):
    """ورودی ریال را با پشتیبانی رقم‌های فارسی/عربی به عدد صحیح تبدیل می‌کند."""
    s = normalize_digits(value)
    if s == "":
        return None
    if not re.fullmatch(r"\d+", s):
        raise ValueError("مبلغ باید عدد صحیح ریال باشد.")
    amount = int(s)
    if amount > 2**63 - 1:
        raise ValueError("مبلغ خارج از محدوده مجاز است.")
    return amount


def parse_jalali_date(value) -> date:
    """رشته شمسی YYYY/MM/DD (یا YYYY-MM-DD) را به date میلادی تبدیل می‌کند."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    s = normalize_digits(value).replace("-", "/")
    parts = s.split("/")
    if len(parts) != 3:
        raise ValueError("تاریخ باید به قالب سال/ماه/روز باشد.")
    y, m, d = (int(p) for p in parts)
    return jdatetime.date(y, m, d).togregorian()


def to_jalali_str(value: date) -> str:
    """date میلادی را به رشته شمسی YYYY/MM/DD تبدیل می‌کند."""
    if not value:
        return "—"
    jd = jdatetime.date.fromgregorian(date=value)
    return f"{jd.year:04d}/{jd.month:02d}/{jd.day:02d}"


def jalali_year(value: date) -> int:
    if not value:
        return 0
    return jdatetime.date.fromgregorian(date=value).year


def today_tehran() -> date:
    """امروز بر اساس منطقه زمانی تهران."""
    return timezone.now().astimezone(TEHRAN_TZ).date()


def now_tehran() -> datetime:
    return timezone.now().astimezone(TEHRAN_TZ)


def validate_national_code(code: str) -> str:
    """اعتبارسنجی کد ملی ایران (۱۰ رقم + رقم کنترل). کد نرمال‌شده را برمی‌گرداند."""
    from django.core.exceptions import ValidationError

    code = normalize_digits(code)
    if not re.fullmatch(r"\d{10}", code):
        raise ValidationError("کد ملی باید ۱۰ رقم باشد.")
    if len(set(code)) == 1:
        raise ValidationError("کد ملی معتبر نیست.")
    total = sum(int(code[i]) * (10 - i) for i in range(9))
    r = total % 11
    check = r if r < 2 else 11 - r
    if check != int(code[9]):
        raise ValidationError("کد ملی معتبر نیست.")
    return code
