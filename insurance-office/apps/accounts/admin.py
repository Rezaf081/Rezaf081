from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import User

@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (("اطلاعات شغلی", {"fields": ("phone", "job_title")}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (("اطلاعات شغلی", {"fields": ("first_name", "last_name", "phone", "job_title")}),)
    list_display = ("username", "first_name", "last_name", "job_title", "is_active", "is_staff")
