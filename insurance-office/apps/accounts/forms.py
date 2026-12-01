"""فرم‌های مدیریت کارکنان و تخصیص یک سطح دسترسی مشخص."""
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

User = get_user_model()
ROLE_GROUPS = ("مدیر دفتر", "کارمند", "مشاهده‌گر")
ROLE_HELP = {
    "مدیر دفتر": "مدیریت کاربران، تنظیمات، ثبت‌ها، گزارش‌ها و پشتیبان‌گیری/بازیابی.",
    "کارمند": "ثبت بیمه، مشاهده پرونده‌ها و انجام پیگیری‌های مجاز؛ بدون مدیریت کاربران و بکاپ.",
    "مشاهده‌گر": "مشاهده و گزارش‌گیری؛ بدون ثبت یا تغییر اطلاعات.",
}


def _role_field():
    return forms.ModelChoiceField(
        queryset=Group.objects.none(),
        label="سطح دسترسی",
        help_text="برای هر کاربر فقط یک سطح دسترسی انتخاب می‌شود.",
        widget=forms.RadioSelect,
        empty_label=None,
    )


class RoleAssignmentMixin:
    def _configure_role(self):
        self.fields["role"].queryset = Group.objects.filter(name__in=ROLE_GROUPS).order_by("name")
        if self.instance and self.instance.pk and not self.is_bound:
            existing = self.instance.groups.filter(name__in=ROLE_GROUPS).first()
            if existing:
                self.initial["role"] = existing.pk

    def _save_role(self, user):
        role = self.cleaned_data["role"]
        # Keep roles mutually exclusive: no accidental permission union.
        user.groups.set([role])


class StaffUserForm(RoleAssignmentMixin, forms.ModelForm):
    role = _role_field()

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "phone", "job_title", "is_active"]
        labels = {
            "username": "نام کاربری",
            "first_name": "نام",
            "last_name": "نام خانوادگی",
            "phone": "شماره تماس",
            "job_title": "سمت یا عنوان شغلی",
            "is_active": "حساب فعال باشد",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._configure_role()

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            self._save_role(user)
        return user


class StaffUserCreateForm(RoleAssignmentMixin, UserCreationForm):
    role = _role_field()

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "phone", "job_title"]
        labels = {
            "username": "نام کاربری",
            "first_name": "نام",
            "last_name": "نام خانوادگی",
            "phone": "شماره تماس",
            "job_title": "سمت یا عنوان شغلی",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._configure_role()
        self.fields["password1"].label = "رمز عبور"
        self.fields["password2"].label = "تکرار رمز عبور"
        self.fields["password1"].help_text = "رمز عبور باید حداقل ۸ کاراکتر و غیرقابل حدس باشد."
        self.fields["password2"].help_text = "همان رمز عبور را دوباره وارد کنید."

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            self._save_role(user)
        return user
