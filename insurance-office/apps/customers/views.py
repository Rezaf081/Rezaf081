"""دفتر بیمه‌گذاران: جستجوی دقیق با کد ملی، پرونده کامل و چاپ A4."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.core.utils import normalize_digits, validate_national_code
from apps.customers.models import Customer
from apps.commitments.models import Installment
from apps.insurance import selectors as insurance_selectors


@login_required
def lookup_page(request):
    return render(request, "customers/lookup.html", {})


@login_required
@require_POST
def lookup(request):
    """جستجوی دقیق کد ملی — کد ملی در URL قرار نمی‌گیرد."""
    code_raw = normalize_digits(request.POST.get("national_code", ""))
    try:
        code = validate_national_code(code_raw)
    except Exception:
        return JsonResponse({"exists": False, "error": "کد ملی معتبر نیست."}, status=400)
    customer = Customer.objects.filter(national_code=code).first()
    if customer:
        return JsonResponse({
            "exists": True,
            "customer_id": customer.pk,
            "first_name": customer.first_name,
            "last_name": customer.last_name,
            "phone": customer.phone,
            "url": reverse("customer_detail", args=[customer.pk]),
        })
    return JsonResponse({"exists": False, "national_code": code})


@login_required
@require_POST
def lookup_suggest(request):
    """پیشنهادهای زنده بر اساس پیشوند کد ملی؛ فقط برای کاربران واردشده."""
    raw = normalize_digits(request.POST.get("national_code", ""))
    if not raw:
        return JsonResponse({"results": [], "can_register": False})
    if not raw.isdigit() or len(raw) > 10:
        return JsonResponse({"error": "فقط رقم وارد کنید.", "results": []}, status=400)

    exact = len(raw) == 10
    if exact:
        try:
            code = validate_national_code(raw)
        except Exception:
            return JsonResponse({"error": "کد ملی ۱۰ رقمی معتبر نیست.", "results": [], "can_register": False}, status=400)
        customers = Customer.objects.filter(national_code=code).order_by("last_name", "first_name")[:8]
    else:
        customers = Customer.objects.filter(national_code__startswith=raw).order_by("last_name", "first_name")[:8]

    results = [{
        "name": f"{customer.first_name} {customer.last_name}".strip(),
        "masked_code": "••••••" + customer.national_code[-4:],
        "url": reverse("customer_detail", args=[customer.pk]),
    } for customer in customers]
    can_register = exact and not results
    return JsonResponse({"results": results, "exact": exact, "can_register": can_register})


@login_required
@require_POST
def prepare_new_record(request):
    """Preserve a valid new customer's code in session, not in a URL."""
    try:
        code = validate_national_code(request.POST.get("national_code", ""))
    except Exception:
        return JsonResponse({"error": "کد ملی معتبر نیست."}, status=400)
    existing = Customer.objects.filter(national_code=code).first()
    if existing:
        return redirect("customer_detail", pk=existing.pk)
    request.session["prefill_national_code"] = code
    return redirect("insurance_new")


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    summary = insurance_selectors.customer_summary(customer)
    records = (
        customer.records.select_related("insurance_type__group", "insurance_company", "created_by")
        .prefetch_related(
            "receipts",
            Prefetch(
                "installments",
                queryset=Installment.objects.annotate(paid_rial_calc=insurance_selectors._paid_annotation())
                .prefetch_related("payments__registered_by"),
            ),
            "cheques", "guarantees",
        )
        .order_by("-created_at")
    )
    return render(request, "customers/detail.html", {
        "customer": customer, "summary": summary, "records": records,
    })


@login_required
def customer_print(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    summary = insurance_selectors.customer_summary(customer)
    records = (
        customer.records.select_related("insurance_type__group", "insurance_company", "created_by")
        .prefetch_related(
            Prefetch(
                "installments",
                queryset=Installment.objects.annotate(paid_rial_calc=insurance_selectors._paid_annotation())
                .prefetch_related("payments__registered_by"),
            ),
            "cheques", "guarantees",
        )
        .order_by("-created_at")
    )
    return render(request, "customers/print.html", {
        "customer": customer, "summary": summary, "records": records,
    })
