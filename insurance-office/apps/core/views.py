"""داشبورد، تنظیمات دفتر و مسیرهای ریشه."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import redirect, render

from apps.core.forms import OfficeSettingsForm
from apps.core.models import OfficeSettings
from apps.core.utils import today_tehran, to_jalali_str
from apps.approvals.models import ApprovalRequest
from apps.insurance import selectors as insurance_selectors


@login_required
def dashboard(request):
    stats = insurance_selectors.dashboard_stats()
    latest = insurance_selectors.latest_records(10)
    approved_requests = []
    approved_requests_count = 0
    if request.user.has_perm("accounts.can_manage_users"):
        approved_qs = ApprovalRequest.objects.filter(status=ApprovalRequest.STATUS_APPROVED)
        approved_requests_count = approved_qs.count()
        approved_requests = list(
            approved_qs.select_related("requested_by", "reviewed_by")
            .order_by("-reviewed_at", "-created_at")[:4]
        )
    return render(request, "dashboard.html", {
        "stats": stats, "latest": latest, "today_jalali": to_jalali_str(today_tehran()),
        "approved_requests": approved_requests, "approved_requests_count": approved_requests_count,
    })


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def office_settings(request):
    office = OfficeSettings.get_solo()
    form = OfficeSettingsForm(request.POST or None, instance=office)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تنظیمات دفتر ذخیره شد.")
        return redirect("settings_office")
    return render(request, "settings/office.html", {"form": form})


def root_redirect(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")
