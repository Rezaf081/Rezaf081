"""
SSE مبتنی بر جدول رویداد پایدار: polling کوتاه روی SystemEvent،
بدون نگه‌داشتن تراکنش باز، با heartbeat و پشتیبانی Last-Event-ID.
"""
import json
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import StreamingHttpResponse
from django.shortcuts import render

from apps.insurance import selectors as insurance_selectors
from apps.realtime.models import SystemEvent

MAX_STREAM_SECONDS = 300  # حداکثر عمر هر اتصال؛ مرورگر خودکار reconnect می‌کند


@login_required
def events_stream(request):
    try:
        last_id = max(0, int(request.headers.get("Last-Event-ID") or request.GET.get("last_id") or 0))
    except (TypeError, ValueError):
        last_id = 0
    poll = settings.SSE_POLL_SECONDS
    heartbeat = settings.SSE_HEARTBEAT_SECONDS
    start = time.time()
    last_heartbeat = time.time()

    def generate():
        nonlocal last_id, last_heartbeat
        # رویداد resync در شروع اتصال برای همگام‌سازی اولیه
        yield f"event: resync\ndata: {json.dumps({'last_id': last_id}, ensure_ascii=False)}\n\n"
        while time.time() - start < MAX_STREAM_SECONDS:
            actor = get_user_model().objects.filter(pk=request.user.pk, is_active=True).first()
            if actor is None:
                break
            events = list(SystemEvent.objects.filter(id__gt=last_id).order_by("id")[:50])
            for ev in events:
                last_id = ev.id
                # Notification type alone is sufficient; never include PII or transaction details.
                if ev.event_type.startswith("backup.") and not actor.has_perm("backups.can_manage_backups"):
                    continue
                payload = {"type": ev.event_type, "id": ev.id}
                yield f"id: {ev.id}\nevent: change\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
            now = time.time()
            if now - last_heartbeat >= heartbeat:
                yield ": heartbeat\n\n"
                last_heartbeat = now
            time.sleep(poll)

    response = StreamingHttpResponse(generate(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@login_required
def alarm_partial(request):
    """قطعه آلارم اقساط معوق برای به‌روزرسانی بدون رفرش."""
    raw = insurance_selectors.overdue_summary()
    summary = {"overdue_count": raw["count"], "overdue_total_rial": raw["total_remaining_rial"]}
    return render(request, "partials/alarm.html", {"summary": summary})
