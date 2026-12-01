from django.contrib import admin
from .models import Receipt

@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ("receipt_number", "insurance_record", "version", "issued_by", "issued_at")
    readonly_fields = tuple(f.name for f in Receipt._meta.fields)
