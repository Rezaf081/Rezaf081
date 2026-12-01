"""اقساط معوق، ثبت/برگشت پرداخت، فهرست چک‌ها و تغییر وضعیت چک."""
import uuid

from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.approvals.models import ApprovalRequest
from apps.approvals.services import ApprovalError, queue_request
from apps.audit.services import audit
from apps.commitments.models import Cheque, ChequeEvent, Installment, InstallmentPayment
from apps.core.search import customer_name_or_code_q
from apps.core.utils import parse_jalali_date, parse_money_rial, today_tehran
from apps.insurance import selectors as insurance_selectors
from apps.realtime.services import emit


def _searched_overdue(request):
    query = (request.GET.get("q", "") or "").strip()[:100]
    qs = insurance_selectors.overdue_installments()
    if query:
        qs = qs.filter(customer_name_or_code_q(query))
    items = list(qs)
    summary = {
        "count": len(items),
        "total_remaining_rial": sum(item.remaining_rial for item in items),
        "debtors": len({item.insurance_record.customer_id for item in items}),
    }
    return query, items, summary


@login_required
def overdue_list(request):
    query, items, summary = _searched_overdue(request)
    # گروه‌بندی نمایشی به تفکیک فرد
    grouped = {}
    for inst in items:
        grouped.setdefault(inst.insurance_record.customer_id, []).append(inst)
    return render(request, "installments/overdue.html", {
        "items": items, "grouped": grouped, "summary": summary, "query": query,
    })


@login_required
def overdue_print(request):
    query, items, summary = _searched_overdue(request)
    return render(request, "installments/overdue_print.html", {
        "items": items, "summary": summary, "query": query,
    })


@login_required
@permission_required("commitments.can_record_payment", raise_exception=True)
@require_POST
def record_payment(request, pk):
    """ثبت پرداخت کامل یا جزئی قسط — با کنترل سقف مانده و idempotency."""
    installment = get_object_or_404(Installment, pk=pk)
    idem = request.POST.get("idempotency_key") or uuid.uuid4().hex
    existing = InstallmentPayment.objects.filter(idempotency_key=idem).first()
    if existing:
        return JsonResponse({"ok": True, "message": "این پرداخت قبلاً ثبت شده بود.", "remaining_rial": installment.remaining_rial})

    try:
        amount_rial = parse_money_rial(request.POST.get("amount_rial", ""))
        if amount_rial is None or amount_rial <= 0:
            return JsonResponse({"ok": False, "error": "مبلغ پرداخت باید بزرگ‌تر از صفر باشد."}, status=400)
        paid_at = parse_jalali_date(request.POST.get("paid_at", ""))
    except Exception:
        return JsonResponse({"ok": False, "error": "مبلغ یا تاریخ پرداخت معتبر نیست."}, status=400)

    with transaction.atomic():
        # قفل منطقی: دوباره‌خوانی مانده داخل تراکنش برای جلوگیری از اضافه‌پرداخت همزمان
        fresh = Installment.objects.select_related("insurance_record").get(pk=installment.pk)
        remaining = fresh.remaining_rial
        if amount_rial > remaining:
            return JsonResponse({"ok": False, "error": "مبلغ پرداخت بیش از مانده قسط است."}, status=400)
        payment = InstallmentPayment.objects.create(
            installment=fresh,
            kind=InstallmentPayment.KIND_PAYMENT,
            amount_rial=amount_rial,
            paid_at=paid_at,
            reference_number=(request.POST.get("reference_number") or "").strip(),
            description=(request.POST.get("description") or "").strip(),
            registered_by=request.user,
            idempotency_key=idem,
        )
        audit(request, "installment.payment_recorded", "InstallmentPayment", payment.pk,
              f"پرداخت قسط {fresh.pk} به مبلغ {amount_rial} ریال")
        emit("installment.payment_recorded", fresh.pk)
        remaining_after = fresh.remaining_rial

    return JsonResponse({"ok": True, "message": "پرداخت ثبت شد.", "remaining_rial": remaining_after})


@login_required
@permission_required("commitments.can_reverse_payment", raise_exception=True)
@require_POST
def reverse_payment(request, pk):
    """برگشت پرداخت با رکورد مرتبط به پرداخت اصلی (نه حذف)."""
    original = get_object_or_404(InstallmentPayment, pk=pk, kind=InstallmentPayment.KIND_PAYMENT)
    idem = request.POST.get("idempotency_key") or uuid.uuid4().hex
    if InstallmentPayment.objects.filter(idempotency_key=idem).exists():
        return JsonResponse({"ok": True, "message": "این برگشت قبلاً ثبت شده بود."})
    try:
        amount_rial = parse_money_rial(request.POST.get("amount_rial", ""))
        if amount_rial is None or amount_rial <= 0:
            return JsonResponse({"ok": False, "error": "مبلغ برگشت باید بزرگ‌تر از صفر باشد."}, status=400)
        paid_at = parse_jalali_date(request.POST.get("paid_at", ""))
    except Exception:
        return JsonResponse({"ok": False, "error": "مبلغ یا تاریخ معتبر نیست."}, status=400)

    already_reversed = original.reversals.aggregate(s=models_sum("amount_rial"))["s"] or 0
    net_paid = original.amount_rial - already_reversed
    if amount_rial > net_paid:
        return JsonResponse({"ok": False, "error": "مبلغ برگشت بیش از پرداخت خالص است."}, status=400)
    if not request.user.has_perm("accounts.can_manage_users"):
        reason = (request.POST.get("description") or "").strip()
        if not reason:
            return JsonResponse({"ok": False, "error": "برای ارسال درخواست به مدیر، نوشتن علت برگشت الزامی است."}, status=400)
        record = original.installment.insurance_record
        try:
            approval, created = queue_request(
                request=request,
                action=ApprovalRequest.ACTION_PAYMENT_REVERSAL,
                target_id=original.pk,
                payload={
                    "amount_rial": amount_rial,
                    "paid_at": paid_at.isoformat(),
                    "reference_number": (request.POST.get("reference_number") or "").strip()[:50],
                    "description": reason[:2000],
                },
                summary=f"برگشت {amount_rial} ریال از پرداخت قسط — {record.customer.full_name}",
                idempotency_key=idem,
            )
        except ApprovalError as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)
        message = "درخواست برگشت برای تأیید مدیر ارسال شد." if created else "این درخواست قبلاً برای تأیید ارسال شده است."
        return JsonResponse({"ok": True, "pending_approval": True, "message": message, "approval_id": approval.pk})

    with transaction.atomic():
        # Recheck under transaction to reject over-reversal if another action raced this request.
        fresh_original = InstallmentPayment.objects.select_for_update().get(pk=original.pk)
        already_reversed = fresh_original.reversals.aggregate(s=models_sum("amount_rial"))["s"] or 0
        if amount_rial > fresh_original.amount_rial - already_reversed:
            return JsonResponse({"ok": False, "error": "مبلغ برگشت بیش از پرداخت خالص است."}, status=400)
        reversal = InstallmentPayment.objects.create(
            installment=original.installment,
            kind=InstallmentPayment.KIND_REVERSAL,
            original_payment=original,
            amount_rial=amount_rial,
            paid_at=paid_at,
            reference_number=(request.POST.get("reference_number") or "").strip(),
            description=(request.POST.get("description") or "").strip(),
            registered_by=request.user,
            idempotency_key=idem,
        )
        audit(request, "installment.payment_reversed", "InstallmentPayment", reversal.pk,
              f"برگشت پرداخت {original.pk} به مبلغ {amount_rial} ریال")
        emit("installment.payment_reversed", original.installment_id)

    return JsonResponse({"ok": True, "message": "برگشت ثبت شد."})


def models_sum(field):
    from django.db.models import Sum
    return Sum(field)


@login_required
def cheque_list(request):
    status_filter = request.GET.get("status", "")
    query = (request.GET.get("q", "") or "").strip()[:100]
    qs = Cheque.objects.select_related("insurance_record__customer", "insurance_record__insurance_type").order_by("due_date")
    if status_filter:
        qs = qs.filter(status=status_filter)
    if query:
        qs = qs.filter(customer_name_or_code_q(query))
    today = today_tehran()
    return render(request, "cheques/list.html", {
        "cheques": qs, "status_filter": status_filter, "query": query, "today": today,
        "statuses": Cheque.STATUSES,
    })


@login_required
@permission_required("commitments.can_change_cheque_status", raise_exception=True)
@require_POST
def cheque_status(request, pk):
    cheque = get_object_or_404(Cheque.objects.select_related("insurance_record__customer"), pk=pk)
    new_status = request.POST.get("new_status", "")
    if new_status not in dict(Cheque.STATUSES):
        return JsonResponse({"ok": False, "error": "وضعیت معتبر نیست."}, status=400)
    if new_status == cheque.status:
        return JsonResponse({"ok": False, "error": "وضعیت جدید با وضعیت فعلی یکسان است."}, status=400)
    try:
        effective_at = timezone.now()
        if request.POST.get("effective_at"):
            d = parse_jalali_date(request.POST["effective_at"])
            effective_at = timezone.make_aware(__import__("datetime").datetime(d.year, d.month, d.day, 12, 0))
    except Exception:
        return JsonResponse({"ok": False, "error": "تاریخ اثر معتبر نیست."}, status=400)

    if not request.user.has_perm("accounts.can_manage_users"):
        reason = (request.POST.get("description") or "").strip()
        if not reason:
            return JsonResponse({"ok": False, "error": "برای ارسال درخواست به مدیر، نوشتن علت تغییر وضعیت الزامی است."}, status=400)
        record = cheque.insurance_record
        try:
            approval, created = queue_request(
                request=request,
                action=ApprovalRequest.ACTION_CHEQUE_STATUS,
                target_id=cheque.pk,
                payload={
                    "new_status": new_status,
                    "effective_at": effective_at.isoformat(),
                    "description": reason[:2000],
                },
                summary=f"تغییر وضعیت چک ردیف {cheque.sequence} برای {record.customer.full_name} به «{dict(Cheque.STATUSES)[new_status]}»",
                idempotency_key=request.POST.get("idempotency_key", ""),
            )
        except ApprovalError as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)
        message = "درخواست تغییر وضعیت چک برای تأیید مدیر ارسال شد." if created else "این درخواست قبلاً برای تأیید ارسال شده است."
        return JsonResponse({"ok": True, "pending_approval": True, "message": message, "approval_id": approval.pk})

    with transaction.atomic():
        previous = cheque.status
        cheque.status = new_status
        cheque.version += 1
        cheque.save(update_fields=["status", "version", "updated_at"])
        ChequeEvent.objects.create(
            cheque=cheque, previous_status=previous, new_status=new_status,
            effective_at=effective_at, actor=request.user,
            description=(request.POST.get("description") or "").strip(),
        )
        audit(request, "cheque.status_changed", "Cheque", cheque.pk, f"{previous} ← {new_status}")
        emit("cheque.status_changed", cheque.pk)
    return JsonResponse({"ok": True, "message": "وضعیت چک تغییر کرد."})
