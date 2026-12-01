"""ایجاد دستی بکاپ از خط فرمان: python manage.py create_backup"""
from django.core.management.base import BaseCommand

from apps.backups import services
from apps.backups.models import BackupHistory


class Command(BaseCommand):
    help = "ایجاد دستی پشتیبان‌گیری"

    def handle(self, *args, **options):
        history = services.create_backup(backup_type=BackupHistory.TYPE_MANUAL)
        self.stdout.write(self.style.SUCCESS(f"Backup created: {history.filename} ({history.file_size} bytes, sha256={history.checksum})"))
