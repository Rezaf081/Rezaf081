"""فهرست سفته‌ها و چک‌های ضمانت و تغییر وضعیت با تاریخچه."""
from datetime import datetime

from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.approvals.models import ApprovalRequest
from apps.approvals.services import ApprovalError, queue_request
from apps.audit.services import audit
from apps.core.search import customer_name_or_code_q
from apps.core.utils import parse_jalali_date
from apps.guarantees.models import Guarantee, GuaranteeEvent
from apps.realtime.services import emit


@login_required
def guarantee_list(request):
    status_filter = request.GET.get("status", "")
    query = (request.GET.get("q", "") or "").strip()[:100]
    qs = Guarantee.objects.select_related("insurance_record__customer", "insurance_record__insurance_type").order_by("-received_date")
    if status_filter:
        qs = qs.filter(status=status_filter)
    if query:
        qs = qs.filter(customer_name_or_code_q(query))
    return render(request, "guarantees/list.html", {
        "guarantees": qs, "status_filter": status_filter, "query": query, "statuses": Guarantee.STATUSES,
    })


@login_required
@permission_required("guarantees.can_change_guarantee_status", raise_exception=True)
@require_POST
def guarantee_status(request, pk):
    guarantee = get_object_or_404(Guarantee.objects.select_related("insurance_record__customer"), pk=pk)
    new_status = request.POST.get("new_status", "")
    if new_status not in dict(Guarantee.STATUSES):
        return JsonResponse({"ok": False, "error": "وضعیت معتبر نیست."}, status=400)
    if new_status == guarantee.status:
        return JsonResponse({"ok": False, "error": "وضعیت جدید با وضعیت فعلی یکسان است."}, status=400)
    try:
        effective_at = timezone.now()
        returned_date = None
        if request.POST.get("effective_at"):
            d = parse_jalali_date(request.POST["effective_at"])
            effective_at = timezone.make_aware(datetime(d.year, d.month, d.day, 12, 0))
            returned_date = d
    except Exception:
        return JsonResponse({"ok": False, "error": "تاریخ اثر معتبر نیست."}, status=400)

    if not request.user.has_perm("accounts.can_manage_users"):
        reason = (request.POST.get("description") or "").strip()
        if not reason:
            return JsonResponse({"ok": False, "error": "برای ارسال درخواست به مدیر، نوشتن علت تغییر وضعیت الزامی است."}, status=400)
        record = guarantee.insurance_record
        try:
            approval, created = queue_request(
                request=request,
                action=ApprovalRequest.ACTION_GUARANTEE_STATUS,
                target_id=guarantee.pk,
                payload={
                    "new_status": new_status,
                    "effective_at": effective_at.isoformat(),
                    "description": reason[:2000],
                },
                summary=f"تغییر وضعیت {guarantee.get_guarantee_type_display()} ردیف {guarantee.sequence} برای {record.customer.full_name} به «{dict(Guarantee.STATUSES)[new_status]}»",
                idempotency_key=request.POST.get("idempotency_key", ""),
            )
        except ApprovalError as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)
        message = "درخواست تغییر وضعیت سفته/ضمانت برای تأیید مدیر ارسال شد." if created else "این درخواست قبلاً برای تأیید ارسال شده است."
        return JsonResponse({"ok": True, "pending_approval": True, "message": message, "approval_id": approval.pk})

    with transaction.atomic():
        previous = guarantee.status
        guarantee.status = new_status
        if new_status == Guarantee.STATUS_RETURNED:
            guarantee.returned_date = returned_date or effective_at.date()
        guarantee.version += 1
        guarantee.save(update_fields=["status", "returned_date", "version", "updated_at"])
        GuaranteeEvent.objects.create(
            guarantee=guarantee, previous_status=previous, new_status=new_status,
            effective_at=effective_at, actor=request.user,
            description=(request.POST.get("description") or "").strip(),
        )
        audit(request, "guarantee.status_changed", "Guarantee", guarantee.pk, f"{previous} ← {new_status}")
        emit("guarantee.status_changed", guarantee.pk)
    return JsonResponse({"ok": True, "message": "وضعیت ضمانت تغییر کرد."})
