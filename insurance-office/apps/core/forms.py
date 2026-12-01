from django import forms

from apps.core.models import OfficeSettings


class OfficeSettingsForm(forms.ModelForm):
    class Meta:
        model = OfficeSettings
        fields = ["name", "phone", "address", "timezone", "print_footer"]
        labels = {
            "name": "نام دفتر",
            "phone": "تلفن دفتر",
            "address": "نشانی دفتر",
            "timezone": "منطقه زمانی",
            "print_footer": "متن پایین رسید چاپی",
        }
