from django.contrib import admin
from .models import Cheque, ChequeEvent, Installment, InstallmentPayment

class InstallmentPaymentInline(admin.TabularInline):
    model = InstallmentPayment
    extra = 0
    readonly_fields = ("kind", "original_payment", "amount_rial", "paid_at", "registered_by", "created_at")

@admin.register(Installment)
class InstallmentAdmin(admin.ModelAdmin):
    list_display = ("insurance_record", "sequence", "amount_rial", "due_date")
    list_filter = ("due_date",)
    inlines = (InstallmentPaymentInline,)

@admin.register(Cheque)
class ChequeAdmin(admin.ModelAdmin):
    list_display = ("insurance_record", "sequence", "amount_rial", "due_date", "status")
    list_filter = ("status",)
    search_fields = ("sayad_id", "serial_number", "insurance_record__customer__national_code")

@admin.register(ChequeEvent)
class ChequeEventAdmin(admin.ModelAdmin):
    list_display = ("cheque", "previous_status", "new_status", "effective_at", "actor")
    readonly_fields = tuple(f.name for f in ChequeEvent._meta.fields)
