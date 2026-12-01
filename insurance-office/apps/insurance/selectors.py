"""کوئری‌های آماده: داشبورد، معوق‌ها، خلاصه پرونده."""
from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce

from apps.core.utils import today_tehran
from apps.commitments.models import Installment
from apps.insurance.models import InsuranceRecord


def _paid_annotation():
    """مبلغ پرداخت‌شده خالص هر قسط = پرداخت‌ها − برگشت‌ها."""
    return Coalesce(
        Sum("payments__amount_rial", filter=Q(payments__kind="payment")), 0
    ) - Coalesce(
        Sum("payments__amount_rial", filter=Q(payments__kind="reversal")), 0
    )


def overdue_installments(today=None):
    """اقساط دارای مانده و سررسید گذشته (سررسید امروز معوق نیست)."""
    today = today or today_tehran()
    qs = (
        Installment.objects.filter(insurance_record__status=InsuranceRecord.STATUS_CONFIRMED)
        .annotate(paid_rial_calc=_paid_annotation())
        .filter(amount_rial__gt=F("paid_rial_calc"), due_date__lt=today)
        .select_related("insurance_record__customer", "insurance_record__insurance_type", "insurance_record__insurance_company")
        .order_by("due_date")
    )
    return qs


def overdue_summary(today=None):
    qs = overdue_installments(today)
    total_remaining = sum(i.amount_rial - i.paid_rial for i in qs)
    debtors = qs.values("insurance_record__customer_id").distinct().count()
    return {"count": qs.count(), "total_remaining_rial": total_remaining, "debtors": debtors}


def upcoming_installments(days=7, today=None):
    today = today or today_tehran()
    until = today + timedelta(days=days)
    return (
        Installment.objects.filter(insurance_record__status=InsuranceRecord.STATUS_CONFIRMED)
        .annotate(paid_rial_calc=_paid_annotation())
        .filter(amount_rial__gt=F("paid_rial_calc"), due_date__gte=today, due_date__lte=until)
        .select_related("insurance_record__customer", "insurance_record__insurance_type")
        .order_by("due_date")
    )


def dashboard_stats():
    from apps.customers.models import Customer

    today = today_tehran()
    overdue = overdue_summary(today)
    return {
        "customers_count": Customer.objects.count(),
        "records_today": InsuranceRecord.objects.filter(created_at__date=today, status=InsuranceRecord.STATUS_CONFIRMED).count(),
        "records_total": InsuranceRecord.objects.filter(status=InsuranceRecord.STATUS_CONFIRMED).count(),
        "overdue_count": overdue["count"],
        "overdue_debtors": overdue["debtors"],
        "overdue_total_rial": overdue["total_remaining_rial"],
    }


def latest_records(limit=10):
    return (
        InsuranceRecord.objects.filter(status=InsuranceRecord.STATUS_CONFIRMED)
        .select_related("customer", "insurance_type", "insurance_company", "created_by")
        .order_by("-created_at")[:limit]
    )


def customer_summary(customer):
    """خلاصه پرونده شخص: مجموع‌ها بدون دوباره‌شماری."""
    records = customer.records.filter(status=InsuranceRecord.STATUS_CONFIRMED)
    today = today_tehran()

    installments = Installment.objects.filter(insurance_record__in=records).annotate(paid_rial_calc=_paid_annotation())
    overdue = [i for i in installments if i.amount_rial > i.paid_rial and i.due_date < today]
    upcoming = [i for i in installments if i.amount_rial > i.paid_rial and i.due_date >= today]

    cheques = customer.records.model.objects.none()  # placeholder برای خوانایی
    from apps.commitments.models import Cheque
    from apps.guarantees.models import Guarantee

    cheque_qs = Cheque.objects.filter(insurance_record__in=records)
    guarantee_qs = Guarantee.objects.filter(insurance_record__in=records)

    return {
        "records_count": records.count(),
        "records_total_rial": records.aggregate(s=Coalesce(Sum("amount_rial"), 0))["s"],
        "first_record_at": records.order_by("created_at").values_list("created_at", flat=True).first(),
        "last_record_at": records.order_by("-created_at").values_list("created_at", flat=True).first(),
        "overdue_count": len(overdue),
        "overdue_total_rial": sum(i.amount_rial - i.paid_rial for i in overdue),
        "upcoming_total_rial": sum(i.amount_rial - i.paid_rial for i in upcoming),
        "cheques_pending_count": cheque_qs.filter(status="pending").count(),
        "cheques_pending_rial": cheque_qs.filter(status="pending").aggregate(s=Coalesce(Sum("amount_rial"), 0))["s"],
        "cheques_overdue_count": cheque_qs.filter(status="pending", due_date__lt=today).count(),
        "cheques_bounced_count": cheque_qs.filter(status="bounced").count(),
        "guarantees_held_count": guarantee_qs.filter(status="held").count(),
        "guarantees_held_rial": guarantee_qs.filter(status="held").aggregate(s=Coalesce(Sum("amount_rial"), 0))["s"],
    }
