"""گزارش‌ها، خروجی Excel و چاپ رسید A5."""
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from apps.audit.services import audit
from apps.core.utils import parse_jalali_date, today_tehran, to_jalali_str
from apps.insurance import selectors as insurance_selectors
from apps.insurance.models import InsuranceRecord
from apps.reports.models import Receipt


@login_required
def reports_index(request):
    today = today_tehran()
    upcoming = list(insurance_selectors.upcoming_installments(days=7))
    overdue = insurance_selectors.overdue_summary()
    from apps.commitments.models import Cheque
    from apps.guarantees.models import Guarantee

    return render(request, "reports/index.html", {
        "today_jalali": to_jalali_str(today),
        "upcoming": upcoming,
        "overdue": overdue,
        "cheques_pending": Cheque.objects.filter(status="pending").count(),
        "cheques_bounced": Cheque.objects.filter(status="bounced").count(),
        "guarantees_held": Guarantee.objects.filter(status="held").count(),
        "records_today": InsuranceRecord.objects.filter(created_at__date=today, status="confirmed").count(),
    })


@login_required
def records_report(request):
    """گزارش ثبت‌های بازه دلخواه با فیلتر نوع بیمه."""
    from_date = request.GET.get("from") or ""
    to_date = request.GET.get("to") or ""
    type_id = request.GET.get("type") or ""
    qs = InsuranceRecord.objects.filter(status="confirmed").select_related(
        "customer", "insurance_type", "insurance_company", "created_by"
    ).order_by("-created_at")
    if from_date:
        try:
            qs = qs.filter(created_at__date__gte=parse_jalali_date(from_date))
        except Exception:
            pass
    if to_date:
        try:
            qs = qs.filter(created_at__date__lte=parse_jalali_date(to_date))
        except Exception:
            pass
    if type_id:
        qs = qs.filter(insurance_type_id=type_id)
    total = qs.aggregate(s=Sum("amount_rial"))["s"] or 0
    from apps.insurance.models import InsuranceType
    return render(request, "reports/records.html", {
        "records": qs, "total_rial": total, "types": InsuranceType.objects.filter(is_active=True),
        "from_date": from_date, "to_date": to_date, "type_id": type_id,
    })


def _safe_cell(value):
    """جلوگیری از Formula Injection در Excel."""
    s = str(value)
    if s[:1] in ("=", "+", "-", "@"):
        return "'" + s
    return s


@login_required
def export_xlsx(request):
    """خروجی Excel گزارش معوق‌ها یا ثبت‌ها."""
    kind = request.GET.get("kind", "overdue")
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "گزارش"
    if kind == "overdue":
        items = insurance_selectors.overdue_installments()
        ws.append(["نام بیمه‌گذار", "کد ملی", "نوع بیمه", "شرکت", "سررسید (شمسی)", "مبلغ قسط (ریال)", "پرداخت‌شده (ریال)", "مانده (ریال)", "روز تأخیر"])
        for inst in items:
            rec = inst.insurance_record
            ws.append([
                _safe_cell(rec.customer.full_name), _safe_cell(rec.customer.national_code),
                _safe_cell(rec.insurance_type.name), _safe_cell(rec.insurance_company.name if rec.insurance_company else ""),
                _safe_cell(to_jalali_str(inst.due_date)),
                inst.amount_rial, inst.paid_rial, inst.amount_rial - inst.paid_rial,
                inst.days_overdue(),
            ])
        filename = "overdue.xlsx"
    else:
        qs = InsuranceRecord.objects.filter(status="confirmed").select_related("customer", "insurance_type", "insurance_company").order_by("-created_at")
        ws.append(["نام بیمه‌گذار", "کد ملی", "نوع بیمه", "شرکت", "مبلغ کل (ریال)", "روش پرداخت", "تاریخ ثبت (شمسی)"])
        for rec in qs:
            ws.append([
                _safe_cell(rec.customer.full_name), _safe_cell(rec.customer.national_code),
                _safe_cell(rec.insurance_type.name), _safe_cell(rec.insurance_company.name if rec.insurance_company else ""),
                rec.amount_rial, _safe_cell(rec.payment_method_display), _safe_cell(to_jalali_str(rec.created_at.date())),
            ])
        filename = "records.xlsx"

    audit(request, "report.exported", "Report", kind, f"خروجی Excel: {kind}")
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response


@login_required
def receipt_print(request, pk):
    receipt = get_object_or_404(Receipt.objects.select_related("insurance_record"), pk=pk)
    return render(request, "receipts/print.html", {"receipt": receipt, "snapshot": receipt.snapshot})
