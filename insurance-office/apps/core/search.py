"""Shared customer lookup filters for operational lists."""
from django.db.models import Q

from apps.core.utils import normalize_digits


def customer_name_or_code_q(value, customer_prefix="insurance_record__customer"):
    """Build a safe AND-across-name-tokens / OR-across-fields customer filter.

    National-code digits are normalized (Persian/Arabic to ASCII); name searches
    accept one or more tokens in either order, e.g. «علی رضایی».
    """
    text = (value or "").strip()
    if not text:
        return Q()

    code = normalize_digits(text)
    code_filter = Q()
    if code.isdigit():
        code_filter = Q(**{f"{customer_prefix}__national_code__icontains": code})

    name_filter = Q()
    for token in text.split():
        name_filter &= (
            Q(**{f"{customer_prefix}__first_name__icontains": token})
            | Q(**{f"{customer_prefix}__last_name__icontains": token})
        )
    return code_filter | name_filter
