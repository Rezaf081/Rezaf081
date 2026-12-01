"""
Worker مستقل پشتیبان‌گیری: python manage.py backup_worker
بدون Redis/Celery؛ هر چند ثانیه تنظیمات را از DB می‌خواند و در صورت رسیدن
زمان اجرا، یک بکاپ جبرانی از وضعیت جاری می‌گیرد.
"""
import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.backups import services
from apps.backups.models import BackupHistory, BackupSettings


class Command(BaseCommand):
    help = "اجرای worker پشتیبان‌گیری خودکار"

    def handle(self, *args, **options):
        self.stdout.write("Backup worker started...")
        while True:
            try:
                bs = BackupSettings.get_solo()
                now = timezone.now()
                if bs.auto_enabled and bs.next_run_at and now >= bs.next_run_at:
                    slot = bs.next_run_at.strftime("%Y%m%d-%H%M")
                    # جلوگیری از ثبت تکراری یک slot
                    if not BackupHistory.objects.filter(schedule_slot=slot, backup_type=BackupHistory.TYPE_AUTO).exists():
                        self.stdout.write(f"Running scheduled backup (slot {slot})...")
                        try:
                            services.create_backup(backup_type=BackupHistory.TYPE_AUTO, schedule_slot=slot)
                            self.stdout.write(self.style.SUCCESS("Backup completed."))
                        except Exception as exc:  # noqa: BLE001
                            self.stdout.write(self.style.ERROR(f"Backup failed: {exc}"))
                            bs.refresh_from_db()
                            bs.next_run_at = services.compute_next_run(bs, after=now)
                            bs.save(update_fields=["next_run_at"])
                elif bs.auto_enabled and not bs.next_run_at:
                    bs.next_run_at = services.compute_next_run(bs)
                    bs.save(update_fields=["next_run_at"])
            except Exception as exc:  # noqa: BLE001
                self.stdout.write(self.style.ERROR(f"Worker error: {exc}"))
            time.sleep(settings.BACKUP_WORKER_POLL_SECONDS)
