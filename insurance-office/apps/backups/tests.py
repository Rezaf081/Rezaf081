"""تست‌های پشتیبان‌گیری: ایجاد، رمزگشایی، بررسی سلامت و زمان‌بندی."""
import os
import sqlite3
import tempfile
from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.backups import services
from apps.backups.models import BackupHistory, BackupSettings


class BackupPipelineTests(TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db_file = os.path.join(self.tmpdir, "test.sqlite3")
        conn = sqlite3.connect(self.db_file)
        conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO sample (value) VALUES ('hello')")
        conn.commit()
        conn.close()
        self.backup_dir = os.path.join(self.tmpdir, "backups")
        self.key_file = os.path.join(self.tmpdir, ".key")

    def test_create_verify_decrypt(self):
        with override_settings(
            DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": self.db_file}},
            BACKUP_DIR=self.backup_dir,
            BACKUP_KEY_FILE=self.key_file,
            BACKUP_ENCRYPTION_KEY="", 
        ):
            history = services.create_backup(backup_type=BackupHistory.TYPE_MANUAL)
            self.assertEqual(history.status, BackupHistory.STATUS_SUCCESS)
            self.assertTrue(os.path.exists(os.path.join(self.backup_dir, history.storage_key)))
            self.assertTrue(services.verify_backup(history))
            raw = services.decrypt_backup_file(history)
            self.assertIn(b"hello", raw)

    def test_next_run_daily_3am_tehran(self):
        bs = BackupSettings(auto_enabled=True, interval_hours=24, start_time="03:00", timezone="Asia/Tehran")
        # ساعت ۰۲:۰۰ تهران → اجرای بعدی امروز ۰۳:۰۰
        after = datetime(2025, 6, 1, 2, 0, tzinfo=ZoneInfo("Asia/Tehran")).astimezone(dt_timezone.utc)
        nxt = services.compute_next_run(bs, after=after)
        local = nxt.astimezone(ZoneInfo("Asia/Tehran"))
        self.assertEqual((local.hour, local.minute), (3, 0))
        self.assertEqual(local.date().isoformat(), "2025-06-01")
        # ساعت ۰۴:۰۰ تهران → اجرای بعدی فردا ۰۳:۰۰
        after2 = datetime(2025, 6, 1, 4, 0, tzinfo=ZoneInfo("Asia/Tehran")).astimezone(dt_timezone.utc)
        nxt2 = services.compute_next_run(bs, after=after2)
        local2 = nxt2.astimezone(ZoneInfo("Asia/Tehran"))
        self.assertEqual(local2.date().isoformat(), "2025-06-02")
