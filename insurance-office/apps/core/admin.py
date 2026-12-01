from django.contrib import admin
from .models import OfficeSettings

@admin.register(OfficeSettings)
class OfficeSettingsAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "timezone")
