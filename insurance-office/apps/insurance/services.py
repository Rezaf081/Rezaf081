"""
منطق تراکنشی ثبت بیمه: مشتری، بیمه، ردیف‌ها، ضمانت، رسید، حسابرسی و رویداد
در یک تراکنش اتمیک. جمع مبالغ در سمت سرور دوباره محاسبه می‌شود.
"""
import hashlib
import json

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import audit
from apps.commitments.models import Cheque, Installment
from apps.core.utils import jalali_year, to_jalali_str, today_tehran, validate_national_code
from apps.customers.models import Customer
from apps.guarantees.models import Guarantee
from apps.insurance.models import InsuranceRecord, InsuranceType
from apps.realtime.services import emit
from apps.reports.models import Receipt


class RecordValidationError(ValidationError):
    pass


def _digest(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


def build_snapshot(record: InsuranceRecord) -> dict:
    """snapshot تغییرناپذیر رسید در لحظه صدور."""
    customer = record.customer
    itype = record.insurance_type
    company = record.insurance_company
    return {
        "customer": {
            "national_code": customer.national_code,
            "first_name": customer.first_name,
            "last_name": customer.last_name,
            "phone": customer.phone,
        },
        "group_name": itype.group.name if itype else "",
        "type_name": itype.name if itype else "",
        "company_name": company.name if company else "",
        "policy_number": record.policy_number,
        "insurance_date": to_jalali_str(record.insurance_date) if record.insurance_date else None,
        "amount_rial": record.amount_rial,
        "payment_method": record.payment_method,
        "advance_rial": record.advance_rial,
        "description": record.description,
        "details": record.insurance_details,
        "installments": [
            {"sequence": i.sequence, "amount_rial": i.amount_rial, "due_date": to_jalali_str(i.due_date), "description": i.description}
            for i in record.installments.all()
        ],
        "cheques": [
            {
                "sequence": c.sequence, "sayad_id": c.sayad_id, "serial_number": c.serial_number,
                "bank_name": c.bank_name, "issuer_name": c.issuer_name, "amount_rial": c.amount_rial,
                "received_date": to_jalali_str(c.received_date), "due_date": to_jalali_str(c.due_date),
            }
            for c in record.cheques.all()
        ],
        "guarantees": [
            {
                "sequence": g.sequence, "type": g.guarantee_type, "serial_number": g.serial_number,
                "amount_rial": g.amount_rial, "received_date": to_jalali_str(g.received_date),
                "issuer_name": g.issuer_name, "description": g.description,
            }
            for g in record.guarantees.all()
        ],
        "created_by": record.created_by.display_name if record.created_by else "",
        "status": record.status,
    }


def _validate_sums(record_data: dict, installments, cheques):
    total = record_data["amount_rial"]
    advance = record_data["advance_rial"]
    method = record_data["payment_method"]
    if total <= 0:
        raise RecordValidationError("مبلغ کل باید بزرگ‌تر از صفر باشد.")
    if advance < 0 or advance > total:
        raise RecordValidationError("پیش‌پرداخت باید بین صفر و مبلغ کل باشد.")
    if method == InsuranceRecord.PAYMENT_CASH:
        if advance != 0:
            raise RecordValidationError("در روش نقدی، مبلغ نقدی برابر مبلغ کل است.")
    elif method == InsuranceRecord.PAYMENT_INSTALLMENT:
        if not installments:
            raise RecordValidationError("در روش قسطی حداقل یک قسط لازم است.")
        s = sum(i["amount_rial"] for i in installments)
        if advance + s != total:
            raise RecordValidationError("جمع پیش‌پرداخت و اقساط باید برابر مبلغ کل باشد.")
    elif method == InsuranceRecord.PAYMENT_CHEQUE:
        if not cheques:
            raise RecordValidationError("در روش چک حداقل یک چک لازم است.")
        s = sum(c["amount_rial"] for c in cheques)
        if advance + s != total:
            raise RecordValidationError("جمع پیش‌پرداخت و چک‌ها باید برابر مبلغ کل باشد.")


@transaction.atomic
def create_record(*, user, customer_data: dict, record_data: dict, installments: list, cheques: list, guarantees: list, idempotency_key: str, request=None):
    """
    ایجاد اتمیک ثبت بیمه. در صورت تکرار idempotency_key، همان رکورد قبلی برگردانده می‌شود.
    برمی‌گرداند: (record, created: bool)
    """
    # --- idempotency: همان کلید فقط برای همان محتوای درخواست قابل تکرار است ---
    national_code = validate_national_code(customer_data["national_code"])
    digest = _digest({
        "customer": {"national_code": national_code, "first_name": customer_data.get("first_name", "").strip(),
                     "last_name": customer_data.get("last_name", "").strip(), "phone": customer_data.get("phone", "").strip()},
        "type": record_data.get("insurance_type_id"), "company": record_data.get("insurance_company_id"),
        "insurance_date": record_data.get("insurance_date"), "policy_number": record_data.get("policy_number", ""),
        "insurance_details": record_data.get("insurance_details") or {},
        "amount": record_data.get("amount_rial"), "method": record_data.get("payment_method"),
        "advance": record_data.get("advance_rial"), "cash_confirmed": bool(record_data.get("cash_confirmed")),
        "advance_confirmed": bool(record_data.get("advance_confirmed")), "description": record_data.get("description", ""),
        "installments": installments, "cheques": cheques, "guarantees": guarantees,
    })
    existing = InsuranceRecord.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        if existing.request_digest != digest:
            raise RecordValidationError("کلید ثبت تکراری با اطلاعات متفاوت استفاده شده است.")
        return existing, False

    # --- مشتری: پرونده یکتا بر اساس کد ملی ---
    customer, customer_created = Customer.objects.get_or_create(
        national_code=national_code,
        defaults={
            "first_name": customer_data.get("first_name", "").strip(),
            "last_name": customer_data.get("last_name", "").strip(),
            "phone": customer_data.get("phone", "").strip(),
        },
    )
    # هویت مشتری موجود در مسیر ثبت بیمه هرگز تغییر داده نمی‌شود.

    # --- اعتبارسنجی نوع/شرکت ---
    itype = InsuranceType.objects.filter(pk=record_data["insurance_type_id"], is_active=True).first()
    if not itype:
        raise RecordValidationError("نوع بیمه انتخاب‌شده معتبر نیست.")
    schema = None
    if record_data.get("schema_id"):
        from apps.insurance.models import InsuranceSchema

        schema = InsuranceSchema.objects.filter(pk=record_data["schema_id"], insurance_type=itype).first()
        if not schema:
            raise RecordValidationError("schema انتخاب‌شده با نوع بیمه مطابقت ندارد.")

    _validate_sums(record_data, installments, cheques)

    record = InsuranceRecord.objects.create(
        customer=customer,
        insurance_type=itype,
        schema=schema,
        insurance_company_id=record_data.get("insurance_company_id") or None,
        idempotency_key=idempotency_key,
        request_digest=digest,
        policy_number=(record_data.get("policy_number") or "").strip(),
        insurance_details=record_data.get("insurance_details") or {},
        insurance_date=record_data["insurance_date"],
        amount_rial=record_data["amount_rial"],
        payment_method=record_data["payment_method"],
        advance_rial=record_data["advance_rial"],
        cash_received_at=timezone.now() if record_data.get("cash_confirmed") else None,
        advance_received_at=timezone.now() if record_data.get("advance_confirmed") and record_data["advance_rial"] > 0 else None,
        description=(record_data.get("description") or "").strip(),
        status=InsuranceRecord.STATUS_CONFIRMED,
        created_by=user,
    )
    for idx, inst in enumerate(installments, start=1):
        Installment.objects.create(
            insurance_record=record,
            sequence=inst.get("sequence") or idx,
            amount_rial=inst["amount_rial"],
            due_date=inst["due_date"],
            description=(inst.get("description") or "").strip(),
        )
    for idx, chq in enumerate(cheques, start=1):
        Cheque.objects.create(
            insurance_record=record,
            sequence=chq.get("sequence") or idx,
            sayad_id=(chq.get("sayad_id") or "").strip(),
            serial_number=(chq.get("serial_number") or "").strip(),
            bank_name=(chq.get("bank_name") or "").strip(),
            issuer_name=(chq.get("issuer_name") or "").strip(),
            amount_rial=chq["amount_rial"],
            received_date=chq["received_date"],
            due_date=chq["due_date"],
            description=(chq.get("description") or "").strip(),
        )
    for idx, grt in enumerate(guarantees, start=1):
        Guarantee.objects.create(
            insurance_record=record,
            sequence=grt.get("sequence") or idx,
            guarantee_type=grt["guarantee_type"],
            serial_number=(grt.get("serial_number") or "").strip(),
            amount_rial=grt["amount_rial"],
            received_date=grt["received_date"],
            issuer_name=(grt.get("issuer_name") or "").strip(),
            description=(grt.get("description") or "").strip(),
        )

    # --- رسید اولیه (snapshot) ---
    snapshot = build_snapshot(record)
    receipt_number = f"RCP-{jalali_year(record.insurance_date or today_tehran())}-{record.pk:06d}"
    snapshot["receipt_number"] = receipt_number
    Receipt.objects.create(
        insurance_record=record,
        receipt_number=receipt_number,
        version=1,
        snapshot=snapshot,
        issued_by=user,
    )

    if request is not None:
        audit(request, "insurance.created", "InsuranceRecord", record.pk, f"ثبت بیمه برای کد ملی {national_code}")
    emit("insurance.created", record.pk)
    return record, True


@transaction.atomic
def cancel_record(*, user, record: InsuranceRecord, reason: str, request=None):
    """ابطال ثبت قطعی با علت، نسخه جدید رسید و حسابرسی. تعهدات باز حذف نمی‌شوند."""
    if record.status == InsuranceRecord.STATUS_CANCELLED:
        raise RecordValidationError("این ثبت قبلاً ابطال شده است.")
    record.status = InsuranceRecord.STATUS_CANCELLED
    record.version += 1
    record.save(update_fields=["status", "version", "updated_at"])

    last_receipt = record.receipts.order_by("-version").first()
    snapshot = build_snapshot(record)
    snapshot["cancellation_reason"] = reason
    receipt_number = f"RCP-{jalali_year(record.insurance_date or today_tehran())}-{record.pk:06d}V{record.version}"
    snapshot["receipt_number"] = receipt_number
    Receipt.objects.create(
        insurance_record=record,
        receipt_number=receipt_number,
        version=record.version,
        previous_receipt=last_receipt,
        snapshot=snapshot,
        issued_by=user,
    )
    if request is not None:
        audit(request, "insurance.cancelled", "InsuranceRecord", record.pk, f"ابطال ثبت بیمه برای {record.customer.full_name}: {reason}")
    emit("insurance.cancelled", record.pk)
    return record
