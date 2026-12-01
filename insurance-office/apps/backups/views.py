"""پنل مدیریت پشتیبان‌گیری — فقط مدیر دارای مجوز."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth.decorators import login_required, permission_required
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.audit.services import audit
from apps.backups import services
from apps.backups.forms import BackupSettingsForm
from apps.backups.models import BackupHistory, BackupSettings
from apps.realtime.services import emit


@login_required
@permission_required("backups.can_manage_backups", raise_exception=True)
def backup_settings(request):
    bs = BackupSettings.get_solo()
    form = BackupSettingsForm(request.POST or None, instance=bs)
    if request.method == "POST" and form.is_valid():
        bs = form.save(commit=False)
        bs.updated_by = request.user
        bs.next_run_at = services.compute_next_run(bs)
        bs.save()
        audit(request, "backup.settings_changed", "BackupSettings", bs.pk, "تغییر تنظیمات پشتیبان‌گیری")
        messages.success(request, "تنظیمات پشتیبان‌گیری ذخیره شد.")
        return redirect("settings_backups")
    history = BackupHistory.objects.order_by("-started_at")[:20]
    return render(request, "settings/backups.html", {"form": form, "bs": bs, "history": history, "remote_enabled": settings.BACKUP_REMOTE_ENABLED})


@login_required
@permission_required("backups.can_manage_backups", raise_exception=True)
@require_POST
def backup_create(request):
    try:
        history = services.create_backup(backup_type=BackupHistory.TYPE_MANUAL, created_by=request.user)
        audit(request, "backup.created", "BackupHistory", history.pk, f"بکاپ دستی {history.filename}")
        emit("backup.status_changed", history.pk)
        messages.success(request, "بکاپ دستی با موفقیت ایجاد شد.")
    except Exception as exc:  # noqa: BLE001
        messages.error(request, f"خطا در ایجاد بکاپ: {exc}")
    return redirect("settings_backups")


@login_required
@permission_required("backups.can_manage_backups", raise_exception=True)
def backup_download(request, pk):
    history = get_object_or_404(BackupHistory, pk=pk, status=BackupHistory.STATUS_SUCCESS)
    try:
        raw = services.decrypt_backup_file(history)
    except Exception as exc:  # noqa: BLE001
        messages.error(request, f"خطا در خواندن بکاپ: {exc}")
        return redirect("settings_backups")
    audit(request, "backup.downloaded", "BackupHistory", history.pk, f"دانلود بکاپ {history.filename}")
    response = HttpResponse(raw, content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="restored-{history.filename}.sqlite3"'
    response["Cache-Control"] = "no-store"
    return response


@login_required
@permission_required("backups.can_restore_backup", raise_exception=True)
@require_POST
def backup_restore(request, pk):
    """بازیابی با احراز هویت مجدد (رمز عبور) و تأیید صریح."""
    history = get_object_or_404(BackupHistory, pk=pk, status=BackupHistory.STATUS_SUCCESS)
    password = request.POST.get("password", "")
    user = authenticate(request, username=request.user.username, password=password)
    if user is None:
        messages.error(request, "رمز عبور صحیح نیست؛ بازیابی انجام نشد.")
        return redirect("settings_backups")
    if request.POST.get("confirm") != "yes":
        messages.error(request, "تأیید صریح عملیات لازم است.")
        return redirect("settings_backups")
    # تعویض DB زنده از داخل request ناامن است: worker و ASGI ممکن است هنوز اتصال داشته باشند.
    # فقط اعتبارسنجی می‌کنیم و بازیابی واقعی باید در maintenance از طریق فرمان CLI انجام شود.
    try:
        services.verify_backup(history)
        audit(request, "backup.restore_requested", "BackupHistory", history.pk,
              f"درخواست بازیابی نسخه {history.job_id}؛ اجرا فقط در maintenance با CLI مجاز است")
        messages.warning(request, f"نسخه بررسی شد، اما درخواست وب دیتابیس را جایگزین نمی‌کند. سرویس‌ها را در maintenance متوقف و فرمان زیر را اجرا کنید: python manage.py restore_backup {history.job_id}")
    except Exception as exc:  # noqa: BLE001
        messages.error(request, f"نسخه پشتیبان معتبر نیست: {exc}")
    return redirect("settings_backups")
