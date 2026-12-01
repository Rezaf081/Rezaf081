"""Manager-only inbox and review actions for staff approval requests."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.approvals.models import ApprovalRequest
from apps.approvals.services import ApprovalError, approve_request, reject_request


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def inbox(request):
    status = request.GET.get("status", ApprovalRequest.STATUS_PENDING)
    if status not in dict(ApprovalRequest.STATUSES):
        status = ApprovalRequest.STATUS_PENDING
    requests = ApprovalRequest.objects.select_related("requested_by", "reviewed_by").filter(status=status)
    return render(request, "approvals/inbox.html", {
        "approval_requests": requests,
        "status_filter": status,
        "statuses": ApprovalRequest.STATUSES,
        "pending_count": ApprovalRequest.objects.filter(status=ApprovalRequest.STATUS_PENDING).count(),
    })


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
@require_POST
def approve(request, pk):
    get_object_or_404(ApprovalRequest, pk=pk)
    try:
        approve_request(approval_id=pk, reviewer=request.user, request=request)
        messages.success(request, "درخواست تأیید و عملیات ثبت شد.")
    except ApprovalError as exc:
        messages.error(request, str(exc))
    return redirect("approval_inbox")


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
@require_POST
def reject(request, pk):
    get_object_or_404(ApprovalRequest, pk=pk)
    try:
        reject_request(
            approval_id=pk, reviewer=request.user, request=request,
            note=request.POST.get("review_note", ""),
        )
        messages.success(request, "درخواست رد شد؛ هیچ تغییری روی مورد اصلی انجام نشد.")
    except ApprovalError as exc:
        messages.error(request, str(exc))
    return redirect("approval_inbox")
