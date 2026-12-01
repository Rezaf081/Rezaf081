"""فرم ثبت بیمه جدید با ردیف‌های پویا، جزئیات ثبت، ابطال و مدیریت انواع/شرکت‌ها."""
import re
import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Prefetch
from django.views.decorators.http import require_GET, require_POST

from apps.approvals.models import ApprovalRequest
from apps.approvals.services import ApprovalError, queue_request
from apps.core.utils import normalize_digits, parse_jalali_date, parse_money_rial, today_tehran, to_jalali_str
from apps.customers.models import Customer
from apps.commitments.models import Installment
from apps.insurance import services, selectors as insurance_selectors
from apps.insurance.models import InsuranceCompany, InsuranceGroup, InsuranceRecord, InsuranceType


def _parse_rows(post, prefix, fields):
    """خواندن ردیف‌های پویا از POST با الگوی prefix_field_index."""
    rows = {}
    pattern = re.compile(rf"^{prefix}_(\w+?)_(\d+)$")
    for key, value in post.items():
        m = pattern.match(key)
        if not m:
            continue
        field, idx = m.group(1), int(m.group(2))
        if field not in fields:
            continue
        rows.setdefault(idx, {})[field] = value
    return [rows[i] for i in sorted(rows)]


def _money_rial(value, label, errors, required=True):
    if value is None or str(value).strip() == "":
        if required:
            errors.append(f"{label} الزامی است.")
        return None
    try:
        return parse_money_rial(value)
    except ValueError:
        errors.append(f"{label} باید عدد صحیح و در محدوده مجاز باشد.")
        return None


def _jalali(value, label, errors, required=True):
    if value is None or str(value).strip() == "":
        if required:
            errors.append(f"{label} الزامی است.")
        return None
    try:
        return parse_jalali_date(value)
    except Exception:
        errors.append(f"{label} معتبر نیست (سال/ماه/روز شمسی).")
        return None


@login_required
@permission_required("insurance.can_create_record", raise_exception=True)
def new_record(request):
    groups = InsuranceGroup.objects.filter(is_active=True)
    types = InsuranceType.objects.filter(is_active=True).select_related("group")
    companies = InsuranceCompany.objects.filter(is_active=True)
    context = {
        "groups": groups, "types": types, "companies": companies,
        "today_jalali": to_jalali_str(today_tehran()),
        "idempotency_key": uuid.uuid4().hex,
        "errors": [], "form_data": {}, "rows": {"installments": [], "cheques": [], "guarantees": []},
    }
    if request.method == "GET":
        code = normalize_digits(request.GET.get("national_code", ""))
        if not code:
            code = normalize_digits(request.session.pop("prefill_national_code", ""))
        if code:
            context["form_data"]["national_code"] = code
            customer = Customer.objects.filter(national_code=code).first()
            if customer:
                context["form_data"].update({
                    "first_name": customer.first_name, "last_name": customer.last_name, "phone": customer.phone,
                })
                context["existing_customer_id"] = customer.pk
        return render(request, "insurance/new.html", context)

    # --- POST: اعتبارسنجی سمت سرور ---
    post = request.POST
    errors = []
    context["form_data"] = {k: post.get(k, "") for k in (
        "national_code", "first_name", "last_name", "phone", "insurance_type_id", "insurance_company_id",
        "amount_rial", "insurance_date", "policy_number", "description", "payment_method", "advance_rial",
    )}
    context["idempotency_key"] = post.get("idempotency_key") or uuid.uuid4().hex

    # مشتری
    customer_data = {
        "national_code": post.get("national_code", ""),
        "first_name": post.get("first_name", ""),
        "last_name": post.get("last_name", ""),
        "phone": post.get("phone", ""),
    }
    if not customer_data["first_name"].strip() or not customer_data["last_name"].strip():
        errors.append("نام و نام خانوادگی الزامی است.")

    # مبلغ کل و تاریخ بیمه
    amount_rial = _money_rial(post.get("amount_rial"), "مبلغ کل (ریال)", errors)
    if amount_rial is not None and amount_rial <= 0:
        errors.append("مبلغ کل باید بزرگ‌تر از صفر باشد.")
    insurance_date = _jalali(post.get("insurance_date"), "تاریخ بیمه", errors)

    method = post.get("payment_method", "")
    if method not in dict(InsuranceRecord.PAYMENT_METHODS):
        errors.append("روش پرداخت معتبر نیست.")

    advance_rial = 0
    if method in (InsuranceRecord.PAYMENT_INSTALLMENT, InsuranceRecord.PAYMENT_CHEQUE):
        adv = _money_rial(post.get("advance_rial"), "پیش‌پرداخت (ریال)", errors, required=False)
        advance_rial = adv or 0
        if advance_rial > 0 and not post.get("advance_confirmed"):
            errors.append("دریافت پیش‌پرداخت باید تأیید شود.")
    if method == InsuranceRecord.PAYMENT_CASH and not post.get("cash_confirmed"):
        errors.append("دریافت وجه نقد باید تأیید شود.")

    # ردیف‌های پویا
    raw_inst = _parse_rows(post, "inst", {"amount", "due", "desc"})
    raw_chq = _parse_rows(post, "chq", {"sayad", "serial", "bank", "issuer", "amount", "received", "due", "desc"})
    raw_grt = _parse_rows(post, "grt", {"type", "serial", "amount", "received", "issuer", "desc"})
    context["rows"] = {"installments": raw_inst, "cheques": raw_chq, "guarantees": raw_grt}

    installments, cheques, guarantees = [], [], []
    if method == InsuranceRecord.PAYMENT_INSTALLMENT:
        for i, row in enumerate(raw_inst, start=1):
            amt = _money_rial(row.get("amount"), f"مبلغ قسط {i}", errors)
            due = _jalali(row.get("due"), f"تاریخ سررسید قسط {i}", errors)
            if amt is not None and due is not None:
                installments.append({"sequence": i, "amount_rial": amt, "due_date": due, "description": row.get("desc", "")})
    if method == InsuranceRecord.PAYMENT_CHEQUE:
        for i, row in enumerate(raw_chq, start=1):
            amt = _money_rial(row.get("amount"), f"مبلغ چک {i}", errors)
            received = _jalali(row.get("received"), f"تاریخ دریافت چک {i}", errors)
            due = _jalali(row.get("due"), f"تاریخ سررسید چک {i}", errors)
            sayad = normalize_digits(row.get("sayad", ""))
            if sayad and not re.fullmatch(r"\d{16}", sayad):
                errors.append(f"شناسه صیادی چک {i} باید ۱۶ رقم باشد.")
            if amt is not None and received is not None and due is not None:
                cheques.append({
                    "sequence": i, "sayad_id": sayad, "serial_number": row.get("serial", ""),
                    "bank_name": row.get("bank", ""), "issuer_name": row.get("issuer", ""),
                    "amount_rial": amt, "received_date": received, "due_date": due,
                    "description": row.get("desc", ""),
                })
    for i, row in enumerate(raw_grt, start=1):
        gtype = row.get("type", "")
        if gtype not in ("promissory_note", "guarantee_cheque"):
            errors.append(f"نوع ضمانت {i} معتبر نیست.")
            continue
        amt = _money_rial(row.get("amount"), f"مبلغ ضمانت {i}", errors)
        received = _jalali(row.get("received"), f"تاریخ دریافت ضمانت {i}", errors)
        if amt is not None and received is not None:
            guarantees.append({
                "sequence": i, "guarantee_type": gtype, "serial_number": row.get("serial", ""),
                "amount_rial": amt, "received_date": received,
                "issuer_name": row.get("issuer", ""), "description": row.get("desc", ""),
            })

    if len(raw_inst) > settings.MAX_DYNAMIC_ROWS or len(raw_chq) > settings.MAX_DYNAMIC_ROWS or len(raw_grt) > settings.MAX_DYNAMIC_ROWS:
        errors.append("تعداد ردیف‌ها بیش از حد مجاز است.")

    record_data = {
        "insurance_type_id": post.get("insurance_type_id") or None,
        "insurance_company_id": post.get("insurance_company_id") or None,
        "schema_id": None,
        "policy_number": post.get("policy_number", ""),
        "insurance_details": {},
        "insurance_date": insurance_date,
        "amount_rial": amount_rial or 0,
        "payment_method": method,
        "advance_rial": advance_rial,
        "cash_confirmed": bool(post.get("cash_confirmed")),
        "advance_confirmed": bool(post.get("advance_confirmed")),
        "description": post.get("description", ""),
    }

    if errors:
        context["errors"] = errors
        return render(request, "insurance/new.html", context)

    try:
        record, created = services.create_record(
            user=request.user,
            customer_data=customer_data,
            record_data=record_data,
            installments=installments,
            cheques=cheques,
            guarantees=guarantees,
            idempotency_key=context["idempotency_key"],
            request=request,
        )
    except (ValidationError, ValueError) as exc:
        context["errors"] = list(exc.messages) if hasattr(exc, "messages") else [str(exc)]
        return render(request, "insurance/new.html", context)

    if not created:
        messages.info(request, "این درخواست قبلاً ثبت شده بود؛ همان نتیجه قبلی نمایش داده شد.")
    else:
        messages.success(request, "بیمه با موفقیت ثبت شد و به داشبورد برگشتید.")
    return redirect("dashboard")


@login_required
def record_detail(request, pk):
    record = get_object_or_404(
        InsuranceRecord.objects.select_related("customer", "insurance_type__group", "insurance_company", "created_by")
        .prefetch_related(
            "receipts",
            Prefetch(
                "installments",
                queryset=Installment.objects.annotate(paid_rial_calc=insurance_selectors._paid_annotation())
                .prefetch_related("payments__registered_by"),
            ),
            "cheques__events__actor",
            "guarantees__events__actor",
        ),
        pk=pk,
    )
    return render(request, "insurance/detail.html", {"record": record, "cancel_request_key": uuid.uuid4().hex})


@login_required
@permission_required("insurance.can_cancel_record", raise_exception=True)
@require_POST
def record_cancel(request, pk):
    record = get_object_or_404(InsuranceRecord.objects.select_related("customer"), pk=pk)
    reason = request.POST.get("reason", "").strip()
    if not reason:
        messages.error(request, "علت ابطال الزامی است.")
        return redirect("record_detail", pk=pk)
    if record.status != InsuranceRecord.STATUS_CONFIRMED:
        messages.error(request, "این ثبت دیگر قابل ابطال نیست.")
        return redirect("record_detail", pk=pk)
    if not request.user.has_perm("accounts.can_manage_users"):
        try:
            approval, created = queue_request(
                request=request,
                action=ApprovalRequest.ACTION_RECORD_CANCEL,
                target_id=record.pk,
                payload={"reason": reason},
                summary=f"ابطال ثبت بیمه — {record.customer.full_name}",
                idempotency_key=request.POST.get("idempotency_key", ""),
            )
            messages.info(request, "درخواست ابطال برای تأیید مدیر ارسال شد." if created else "این درخواست قبلاً ارسال شده و در انتظار بررسی مدیر است.")
        except ApprovalError as exc:
            messages.error(request, str(exc))
        return redirect("record_detail", pk=pk)
    try:
        services.cancel_record(user=request.user, record=record, reason=reason, request=request)
        messages.success(request, "ثبت ابطال شد.")
    except ValidationError as exc:
        messages.error(request, str(exc))
    return redirect("record_detail", pk=pk)


@require_GET
@login_required
def types_json(request):
    group_id = request.GET.get("group")
    qs = InsuranceType.objects.filter(is_active=True)
    if group_id:
        qs = qs.filter(group_id=group_id)
    return JsonResponse([{"id": t.pk, "name": t.name, "group_id": t.group_id} for t in qs], safe=False)


# --- مدیریت انواع بیمه و شرکت‌ها (مدیر) ---

@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def types_manage(request):
    types = InsuranceType.objects.select_related("group").order_by("group__sort_order", "name")
    groups = InsuranceGroup.objects.all()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            name = request.POST.get("name", "").strip()
            group_id = request.POST.get("group_id")
            if name and group_id:
                InsuranceType.objects.create(name=name, group_id=group_id, code=f"CUSTOM-{InsuranceType.objects.count() + 1}")
                messages.success(request, "نوع بیمه ایجاد شد.")
        elif action == "toggle":
            t = get_object_or_404(InsuranceType, pk=request.POST.get("pk"))
            t.is_active = not t.is_active
            t.save(update_fields=["is_active"])
            messages.success(request, "وضعیت نوع بیمه تغییر کرد.")
        return redirect("settings_types")
    return render(request, "settings/types.html", {"types": types, "groups": groups})


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def companies_manage(request):
    companies = InsuranceCompany.objects.order_by("name")
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            name = request.POST.get("name", "").strip()
            if name:
                InsuranceCompany.objects.get_or_create(name=name)
                messages.success(request, "شرکت بیمه ایجاد شد.")
        elif action == "toggle":
            c = get_object_or_404(InsuranceCompany, pk=request.POST.get("pk"))
            c.is_active = not c.is_active
            c.save(update_fields=["is_active"])
            messages.success(request, "وضعیت شرکت تغییر کرد.")
        return redirect("settings_companies")
    return render(request, "settings/companies.html", {"companies": companies})
