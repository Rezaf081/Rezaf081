from django.contrib import admin
from .models import Customer

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("national_code", "first_name", "last_name", "phone", "updated_at")
    search_fields = ("national_code",)
    readonly_fields = ("national_code",)
