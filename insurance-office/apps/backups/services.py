"""
پشتیبان‌گیری SQLite: Online Backup API → بررسی سلامت → GZIP → رمزنگاری
احرازاصالت‌شده (Fernet/AES) → SHA-256 و manifest → انتشار اتمیک → retention.
"""
import gzip
import hashlib
import io
import json
import os
import sqlite3
import uuid
from datetime import timedelta, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.utils import timezone

from apps.backups.models import BackupHistory, BackupSettings


def get_fernet():
    from cryptography.fernet import Fernet

    key = (settings.BACKUP_ENCRYPTION_KEY or "").strip()
    if not key:
        key_file = Path(settings.BACKUP_KEY_FILE)
        key_file.parent.mkdir(parents=True, exist_ok=True)
        if key_file.exists():
            key = key_file.read_text().strip()
        else:
            key = Fernet.generate_key().decode()
            key_file.write_text(key)
            try:
                os.chmod(key_file, 0o600)
            except OSError:
                pass
    return Fernet(key.encode())


def _db_path():
    return Path(settings.DATABASES["default"]["NAME"])


def _backup_dir():
    d = Path(settings.BACKUP_DIR)
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def _verify_sqlite(path: Path):
    conn = sqlite3.connect(str(path))
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise RuntimeError(f"integrity_check ناموفق: {result}")
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError("foreign_key_check نقض دارد.")
    finally:
        conn.close()


def create_backup(*, backup_type=BackupHistory.TYPE_MANUAL, created_by=None, schedule_slot=""):
    """اجرای کامل یک بکاپ و ثبت نتیجه در BackupHistory."""
    job_id = f"bkp-{uuid.uuid4().hex[:12]}"
    history = BackupHistory.objects.create(
        job_id=job_id, backup_type=backup_type, schedule_slot=schedule_slot,
        status=BackupHistory.STATUS_RUNNING, created_by=created_by, started_at=timezone.now(),
    )
    tmp_plain = None
    try:
        backup_dir = _backup_dir()
        # ۱) snapshot با Online Backup API (کپی مستقیم فایل در حالت WAL ممنوع است)
        tmp_plain = backup_dir / f".tmp-{job_id}.sqlite3"
        src = sqlite3.connect(str(_db_path()), timeout=30)
        try:
            dst = sqlite3.connect(str(tmp_plain))
            try:
                src.backup(dst)
            finally:
                dst.close()
                try:
                    os.chmod(tmp_plain, 0o600)
                except OSError:
                    pass
        finally:
            src.close()

        # ۲) بررسی سلامت فایل مقصد
        _verify_sqlite(tmp_plain)

        # ۳) فشرده‌سازی و رمزنگاری
        raw = tmp_plain.read_bytes()
        gz = gzip.compress(raw, compresslevel=6)
        encrypted = get_fernet().encrypt(gz)

        checksum = hashlib.sha256(encrypted).hexdigest()
        stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
        filename = f"backup-{stamp}-{job_id}.enc"
        final_path = backup_dir / filename
        tmp_enc = backup_dir / f".tmp-{job_id}.enc"
        tmp_enc.write_bytes(encrypted)
        os.chmod(tmp_enc, 0o600)
        os.replace(tmp_enc, final_path)  # انتشار اتمیک

        # ۴) manifest
        manifest = {
            "format_version": 1,
            "job_id": job_id,
            "created_at": timezone.now().isoformat(),
            "original_size": len(raw),
            "encrypted_size": len(encrypted),
            "sha256": checksum,
            "algorithm": "Fernet(AES128-CBC+HMAC-SHA256) over GZIP",
        }
        manifest_path = backup_dir / f"{filename}.manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(manifest_path, 0o600)
        except OSError:
            pass

        history.status = BackupHistory.STATUS_SUCCESS
        history.filename = filename
        history.storage_key = filename
        history.file_size = len(encrypted)
        history.checksum = checksum
        history.completed_at = timezone.now()
        history.remote_status = "not_configured" if not settings.BACKUP_REMOTE_ENABLED else "pending"
        history.save(update_fields=["status", "filename", "storage_key", "file_size", "checksum", "completed_at", "remote_status"])

        # ۵) به‌روزرسانی تنظیمات زمان‌بندی
        bs = BackupSettings.get_solo()
        bs.last_success_at = history.completed_at
        bs.next_run_at = compute_next_run(bs, after=history.completed_at)
        bs.save(update_fields=["last_success_at", "next_run_at"])

        apply_retention()
        return history
    except Exception as exc:  # noqa: BLE001 — خطا در تاریخچه ثبت می‌شود
        history.status = BackupHistory.STATUS_FAILED
        history.error_code = type(exc).__name__
        history.error_summary = str(exc)[:500]
        history.completed_at = timezone.now()
        history.save(update_fields=["status", "error_code", "error_summary", "completed_at"])
        raise
    finally:
        if tmp_plain and tmp_plain.exists():
            tmp_plain.unlink()


def decrypt_backup_file(history: BackupHistory) -> bytes:
    """رمزگشایی و بازگرداندن بایت‌های دیتابیس اصلی (برای دانلود/بازیابی)."""
    path = _backup_dir() / history.storage_key
    encrypted = path.read_bytes()
    if hashlib.sha256(encrypted).hexdigest() != history.checksum:
        raise RuntimeError("checksum فایل بکاپ با رکورد مطابقت ندارد.")
    gz = get_fernet().decrypt(encrypted)
    return gzip.decompress(gz)


def verify_backup(history: BackupHistory) -> bool:
    """بررسی کامل یک بکاپ: checksum، رمزگشایی و سلامت SQLite."""
    raw = decrypt_backup_file(history)
    tmp = _backup_dir() / f".verify-{history.job_id}.sqlite3"
    try:
        tmp.write_bytes(raw)
        _verify_sqlite(tmp)
        return True
    finally:
        if tmp.exists():
            tmp.unlink()


def apply_retention():
    """حذف بکاپ‌های قدیمی‌تر از retention؛ آخرین نسخه سالم هرگز حذف نمی‌شود."""
    bs = BackupSettings.get_solo()
    cutoff = timezone.now() - timedelta(days=bs.retention_days)
    successes = BackupHistory.objects.filter(status=BackupHistory.STATUS_SUCCESS).order_by("-completed_at")
    keep_id = successes.first().pk if successes.exists() else None
    old = BackupHistory.objects.filter(status=BackupHistory.STATUS_SUCCESS, completed_at__lt=cutoff).exclude(pk=keep_id)
    backup_dir = _backup_dir()
    for h in old:
        for name in (h.storage_key, f"{h.storage_key}.manifest.json"):
            p = backup_dir / name
            if p.exists():
                p.unlink()
        h.delete()


def compute_next_run(bs: BackupSettings, after=None):
    """محاسبه اجرای بعدی: برای فاصله ۲۴ ساعت، هر روز ساعت start_time به وقت تهران."""
    from zoneinfo import ZoneInfo

    after = after or timezone.now()
    tz = ZoneInfo(bs.timezone or "Asia/Tehran")
    local = after.astimezone(tz)
    if bs.interval_hours == 24:
        hh, mm = (int(x) for x in bs.start_time.split(":"))
        candidate = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate <= local:
            candidate += timedelta(days=1)
        return candidate.astimezone(dt_timezone.utc)
    anchor = bs.schedule_anchor_at or after
    elapsed = (after - anchor).total_seconds()
    step = bs.interval_hours * 3600
    n = int(elapsed // step) + 1
    return anchor + timedelta(seconds=n * step)


def restore_from_history(history: BackupHistory):
    """
    بازیابی کنترل‌شده: بررسی کامل، بکاپ اضطراری از وضعیت فعلی،
    جایگزینی اتمیک فایل دیتابیس و حذف WAL/SHM قدیمی.
    (پس از بازیابی، سرویس وب باید restart شود.)
    """
    if not verify_backup(history):
        raise RuntimeError("بررسی سلامت بکاپ ناموفق بود.")
    # بکاپ اضطراری از وضعیت فعلی
    emergency = create_backup(backup_type=BackupHistory.TYPE_MANUAL)
    raw = decrypt_backup_file(history)
    db_path = _db_path()
    tmp = db_path.with_suffix(".restore-tmp")
    tmp.write_bytes(raw)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    _verify_sqlite(tmp)
    os.chmod(tmp, 0o600)
    connection.close_all()
    os.replace(tmp, db_path)
    for suffix in ("-wal", "-shm"):
        wal = Path(str(db_path) + suffix)
        if wal.exists():
            wal.unlink()
    return emergency
