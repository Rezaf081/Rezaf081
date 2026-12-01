"""Transactional queuing and manager execution of sensitive staff actions."""
from datetime import date, datetime
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.approvals.models import ApprovalRequest
from apps.audit.services import audit
from apps.commitments.models import Cheque, ChequeEvent, InstallmentPayment
from apps.guarantees.models import Guarantee, GuaranteeEvent
from apps.realtime.services import emit


class ApprovalError(Exception):
    """A request could not be safely accepted or applied."""


def queue_request(*, request, action, target_id, payload, summary, idempotency_key=""):
    """Persist a validated employee request without changing the target object."""
    key = (idempotency_key or uuid.uuid4().hex).strip()
    if not key or len(key) > 64:
        raise ApprovalError("شناسه یکتای درخواست معتبر نیست؛ دوباره تلاش کنید.")
    defaults = {
        "action": action,
        "target_id": target_id,
        "payload": payload,
        "summary": summary[:300],
        "requested_by": request.user,
    }
    approval, created = ApprovalRequest.objects.get_or_create(idempotency_key=key, defaults=defaults)
    if not created and (
        approval.action != action or approval.target_id != target_id or approval.requested_by_id != request.user.pk
    ):
        raise ApprovalError("این درخواست قبلاً برای عملیات دیگری استفاده شده است؛ صفحه را تازه کنید.")
    if created:
        audit(request, "approval.requested", "ApprovalRequest", approval.pk, f"درخواست اقدام {action} برای شناسه {target_id}")
        emit("approval.created", approval.pk)
    return approval, created


def _effective_datetime(value):
    try:
        result = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise ApprovalError("زمان اثر درخواست معتبر نیست.")
    return timezone.make_aware(result) if timezone.is_naive(result) else result


def _apply_record_cancel(approval, reviewer, request):
    from apps.insurance import services as insurance_services
    from apps.insurance.models import InsuranceRecord

    try:
        record = InsuranceRecord.objects.select_for_update().get(pk=approval.target_id)
    except InsuranceRecord.DoesNotExist:
        raise ApprovalError("ثبت بیمهٔ موردنظر دیگر وجود ندارد.")
    try:
        insurance_services.cancel_record(
            user=reviewer, record=record, reason=approval.payload["reason"], request=request,
        )
    except (KeyError, ValidationError, ValueError) as exc:
        raise ApprovalError(str(exc))


def _apply_payment_reversal(approval, reviewer, request):
    try:
        original = InstallmentPayment.objects.select_for_update().select_related("installment").get(
            pk=approval.target_id, kind=InstallmentPayment.KIND_PAYMENT,
        )
    except InstallmentPayment.DoesNotExist:
        raise ApprovalError("پرداخت اصلی وجود ندارد یا قابل برگشت نیست.")
    payload = approval.payload
    try:
        amount = int(payload["amount_rial"])
        paid_at = date.fromisoformat(payload["paid_at"])
    except (KeyError, TypeError, ValueError):
        raise ApprovalError("مبلغ یا تاریخ برگشت ذخیره‌شده معتبر نیست.")
    if amount <= 0:
        raise ApprovalError("مبلغ برگشت باید بزرگ‌تر از صفر باشد.")
    already_reversed = original.reversals.aggregate(total=Sum("amount_rial"))["total"] or 0
    if amount > original.amount_rial - already_reversed:
        raise ApprovalError("مبلغ برگشت از ماندهٔ قابل‌برگشت بیشتر است؛ درخواست رد یا اصلاح شود.")
    reversal = InstallmentPayment.objects.create(
        installment=original.installment,
        kind=InstallmentPayment.KIND_REVERSAL,
        original_payment=original,
        amount_rial=amount,
        paid_at=paid_at,
        reference_number=payload.get("reference_number", "")[:50],
        description=payload.get("description", "")[:2000],
        registered_by=reviewer,
        idempotency_key=f"approval-{approval.pk}",
    )
    audit(request, "installment.payment_reversed", "InstallmentPayment", reversal.pk,
          f"برگشت پرداخت {original.pk} با تأیید درخواست {approval.pk} به مبلغ {amount} ریال")
    emit("installment.payment_reversed", original.installment_id)


def _apply_cheque_status(approval, reviewer, request):
    try:
        cheque = Cheque.objects.select_for_update().get(pk=approval.target_id)
    except Cheque.DoesNotExist:
        raise ApprovalError("چک موردنظر دیگر وجود ندارد.")
    payload = approval.payload
    new_status = payload.get("new_status", "")
    if new_status not in dict(Cheque.STATUSES) or new_status == cheque.status:
        raise ApprovalError("وضعیت چک تغییر کرده یا وضعیت درخواستی معتبر نیست.")
    effective_at = _effective_datetime(payload.get("effective_at"))
    previous = cheque.status
    cheque.status = new_status
    cheque.version += 1
    cheque.save(update_fields=["status", "version", "updated_at"])
    ChequeEvent.objects.create(
        cheque=cheque, previous_status=previous, new_status=new_status,
        effective_at=effective_at, actor=reviewer, description=payload.get("description", "")[:2000],
    )
    audit(request, "cheque.status_changed", "Cheque", cheque.pk,
          f"{previous} ← {new_status} با تأیید درخواست {approval.pk}")
    emit("cheque.status_changed", cheque.pk)


def _apply_guarantee_status(approval, reviewer, request):
    try:
        guarantee = Guarantee.objects.select_for_update().get(pk=approval.target_id)
    except Guarantee.DoesNotExist:
        raise ApprovalError("سفته/ضمانت موردنظر دیگر وجود ندارد.")
    payload = approval.payload
    new_status = payload.get("new_status", "")
    if new_status not in dict(Guarantee.STATUSES) or new_status == guarantee.status:
        raise ApprovalError("وضعیت سفته/ضمانت تغییر کرده یا وضعیت درخواستی معتبر نیست.")
    effective_at = _effective_datetime(payload.get("effective_at"))
    previous = guarantee.status
    guarantee.status = new_status
    if new_status == Guarantee.STATUS_RETURNED:
        guarantee.returned_date = effective_at.date()
    guarantee.version += 1
    guarantee.save(update_fields=["status", "returned_date", "version", "updated_at"])
    GuaranteeEvent.objects.create(
        guarantee=guarantee, previous_status=previous, new_status=new_status,
        effective_at=effective_at, actor=reviewer, description=payload.get("description", "")[:2000],
    )
    audit(request, "guarantee.status_changed", "Guarantee", guarantee.pk,
          f"{previous} ← {new_status} با تأیید درخواست {approval.pk}")
    emit("guarantee.status_changed", guarantee.pk)


_APPLIERS = {
    ApprovalRequest.ACTION_RECORD_CANCEL: _apply_record_cancel,
    ApprovalRequest.ACTION_PAYMENT_REVERSAL: _apply_payment_reversal,
    ApprovalRequest.ACTION_CHEQUE_STATUS: _apply_cheque_status,
    ApprovalRequest.ACTION_GUARANTEE_STATUS: _apply_guarantee_status,
}


@transaction.atomic
def approve_request(*, approval_id, reviewer, request):
    if not reviewer.has_perm("accounts.can_manage_users"):
        raise ApprovalError("فقط مدیر دفتر اجازهٔ تأیید درخواست‌ها را دارد.")
    try:
        approval = ApprovalRequest.objects.select_for_update().get(pk=approval_id)
    except ApprovalRequest.DoesNotExist:
        raise ApprovalError("درخواست پیدا نشد.")
    if approval.status != ApprovalRequest.STATUS_PENDING:
        raise ApprovalError("این درخواست قبلاً بررسی شده است.")
    applier = _APPLIERS.get(approval.action)
    if applier is None:
        raise ApprovalError("نوع عملیات این درخواست پشتیبانی نمی‌شود.")
    applier(approval, reviewer, request)
    approval.mark_reviewed(reviewer=reviewer, status=ApprovalRequest.STATUS_APPROVED)
    approval.save(update_fields=["status", "reviewed_by", "review_note", "reviewed_at"])
    audit(request, "approval.approved", "ApprovalRequest", approval.pk, f"تأیید و اجرای درخواست {approval.action}")
    emit("approval.reviewed", approval.pk)
    return approval


@transaction.atomic
def reject_request(*, approval_id, reviewer, request, note=""):
    if not reviewer.has_perm("accounts.can_manage_users"):
        raise ApprovalError("فقط مدیر دفتر اجازهٔ بررسی درخواست‌ها را دارد.")
    try:
        approval = ApprovalRequest.objects.select_for_update().get(pk=approval_id)
    except ApprovalRequest.DoesNotExist:
        raise ApprovalError("درخواست پیدا نشد.")
    if approval.status != ApprovalRequest.STATUS_PENDING:
        raise ApprovalError("این درخواست قبلاً بررسی شده است.")
    approval.mark_reviewed(reviewer=reviewer, status=ApprovalRequest.STATUS_REJECTED, note=note)
    approval.save(update_fields=["status", "reviewed_by", "review_note", "reviewed_at"])
    audit(request, "approval.rejected", "ApprovalRequest", approval.pk, "رد درخواست کارمند")
    emit("approval.reviewed", approval.pk)
    return approval
