from django.contrib import admin
from .models import SystemEvent

@admin.register(SystemEvent)
class SystemEventAdmin(admin.ModelAdmin):
    list_display = ("id", "event_type", "entity_id", "scope", "created_at")
    readonly_fields = tuple(f.name for f in SystemEvent._meta.fields)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
