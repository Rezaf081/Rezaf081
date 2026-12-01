from django.contrib import admin
from .models import InsuranceCompany, InsuranceGroup, InsuranceRecord, InsuranceSchema, InsuranceType

@admin.register(InsuranceGroup)
class InsuranceGroupAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")

@admin.register(InsuranceType)
class InsuranceTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "group", "is_active")
    list_filter = ("group", "is_active")
    search_fields = ("code", "name")

@admin.register(InsuranceSchema)
class InsuranceSchemaAdmin(admin.ModelAdmin):
    list_display = ("insurance_type", "version")

@admin.register(InsuranceCompany)
class InsuranceCompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active")
    search_fields = ("name", "code")

@admin.register(InsuranceRecord)
class InsuranceRecordAdmin(admin.ModelAdmin):
    list_display = ("customer", "insurance_type", "amount_rial", "payment_method", "status", "created_at")
    search_fields = ("customer__national_code", "policy_number")
    list_filter = ("status", "payment_method", "insurance_type__group")
    readonly_fields = ("idempotency_key", "request_digest", "created_at", "updated_at")
