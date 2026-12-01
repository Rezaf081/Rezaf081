"""فیلترهای نمایشی: ارقام فارسی، تاریخ شمسی، مبلغ ریال."""
from django import template

from apps.core.utils import format_number, format_rial, to_fa, to_jalali_str

register = template.Library()


@register.filter
def fa(value):
    return to_fa(value)


@register.filter
def num(value):
    return format_number(value)


@register.filter
def rial(value):
    """عدد صحیح ریالی را با جداکننده و پسوند ریال نمایش می‌دهد."""
    return format_rial(value)


@register.filter
def jalali(value):
    return to_jalali_str(value)


@register.filter
def jalali_dt(value):
    if not value:
        return "—"
    try:
        return to_jalali_str(value.date()) + " — " + to_fa(value.strftime("%H:%M"))
    except Exception:
        return str(value)
