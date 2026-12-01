from django.contrib import admin
from .models import BackupHistory, BackupSettings

@admin.register(BackupSettings)
class BackupSettingsAdmin(admin.ModelAdmin):
    list_display = ("auto_enabled", "interval_hours", "start_time", "retention_days", "timezone", "next_run_at")

@admin.register(BackupHistory)
class BackupHistoryAdmin(admin.ModelAdmin):
    list_display = ("job_id", "backup_type", "status", "file_size", "started_at", "completed_at")
    readonly_fields = tuple(f.name for f in BackupHistory._meta.fields)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
