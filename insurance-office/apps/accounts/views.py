"""مدیریت کارکنان — فقط مدیر دارای مجوز can_manage_users."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.forms import StaffUserCreateForm, StaffUserForm
from apps.audit.services import audit

User = get_user_model()


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def user_list(request):
    users = User.objects.prefetch_related("groups").order_by("username")
    return render(request, "settings/users.html", {"users": users})


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def user_create(request):
    form = StaffUserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        audit(request, "user.created", "User", user.pk, f"ایجاد کاربر {user.username}")
        messages.success(request, "کاربر جدید ایجاد شد.")
        return redirect("settings_users")
    return render(request, "settings/user_form.html", {"form": form, "title": "کاربر جدید"})


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = StaffUserForm(request.POST or None, instance=user)
    if request.method == "POST" and form.is_valid():
        form.save()
        audit(request, "user.updated", "User", user.pk, f"ویرایش کاربر {user.username}")
        messages.success(request, "اطلاعات کاربر به‌روزرسانی شد.")
        return redirect("settings_users")
    return render(request, "settings/user_form.html", {"form": form, "title": "ویرایش کاربر"})


@login_required
@permission_required("accounts.can_manage_users", raise_exception=True)
@require_POST
def user_toggle_active(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, "نمی‌توانید حساب خودتان را غیرفعال کنید.")
        return redirect("settings_users")
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    audit(request, "user.toggled", "User", user.pk, f"{'فعال' if user.is_active else 'غیرفعال'} شدن کاربر {user.username}")
    messages.success(request, "وضعیت کاربر تغییر کرد.")
    return redirect("settings_users")
