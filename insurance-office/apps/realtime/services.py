"""انتشار رویداد در همان تراکنش عملیات (پس از commit برای خواننده قابل مشاهده است)."""
from apps.realtime.models import SystemEvent


def emit(event_type, entity_id="", scope="all"):
    return SystemEvent.objects.create(event_type=event_type, entity_id=str(entity_id), scope=scope)
