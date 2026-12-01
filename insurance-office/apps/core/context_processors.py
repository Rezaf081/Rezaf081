"""قرار دادن تنظیمات دفتر در همه قالب‌ها."""
from apps.core.models import OfficeSettings


def office_context(request):
    try:
        office = OfficeSettings.get_solo()
    except Exception:
        office = None
    return {"office": office}
