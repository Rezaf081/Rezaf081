from django.contrib import admin
from .models import Guarantee, GuaranteeEvent

@admin.register(Guarantee)
class GuaranteeAdmin(admin.ModelAdmin):
    list_display = ("insurance_record", "sequence", "guarantee_type", "amount_rial", "status", "received_date")
    list_filter = ("status", "guarantee_type")
    search_fields = ("serial_number", "issuer_name", "insurance_record__customer__national_code")

@admin.register(GuaranteeEvent)
class GuaranteeEventAdmin(admin.ModelAdmin):
    list_display = ("guarantee", "previous_status", "new_status", "effective_at", "actor")
    readonly_fields = tuple(f.name for f in GuaranteeEvent._meta.fields)
