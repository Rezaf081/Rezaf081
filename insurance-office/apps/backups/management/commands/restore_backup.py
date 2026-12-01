"""
بازیابی از خط فرمان: python manage.py restore_backup <job_id>
قبل از اجرا، سرویس وب را متوقف کنید. پس از اجرا، سرویس را راه‌اندازی کنید.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.backups import services
from apps.backups.models import BackupHistory


class Command(BaseCommand):
    help = "بازیابی دیتابیس از یک بکاپ موجود"

    def add_arguments(self, parser):
        parser.add_argument("job_id", help="شناسه job بکاپ (BackupHistory.job_id)")

    def handle(self, *args, **options):
        history = BackupHistory.objects.filter(job_id=options["job_id"], status=BackupHistory.STATUS_SUCCESS).first()
        if not history:
            raise CommandError("بکاپ موفقی با این job_id یافت نشد.")
        self.stdout.write(f"Verifying backup {history.filename}...")
        emergency = services.restore_from_history(history)
        self.stdout.write(self.style.SUCCESS(f"Restore completed. Emergency backup: {emergency.filename}"))
        self.stdout.write("Restart the web service now.")
