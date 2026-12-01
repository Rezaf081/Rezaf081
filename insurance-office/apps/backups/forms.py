from django import forms

from apps.backups.models import BackupSettings


class BackupSettingsForm(forms.ModelForm):
    class Meta:
        model = BackupSettings
        fields = ["auto_enabled", "interval_hours", "start_time", "retention_days", "timezone"]
        labels = {
            "auto_enabled": "بکاپ خودکار فعال",
            "interval_hours": "فاصله زمانی (ساعت)",
            "start_time": "ساعت شروع (HH:MM)",
            "retention_days": "مدت نگهداری (روز)",
            "timezone": "منطقه زمانی",
        }

    def clean_interval_hours(self):
        v = self.cleaned_data["interval_hours"]
        if v <= 0:
            raise forms.ValidationError("فاصله باید بزرگ‌تر از صفر باشد.")
        return v

    def clean_retention_days(self):
        v = self.cleaned_data["retention_days"]
        if v <= 0:
            raise forms.ValidationError("مدت نگهداری باید بزرگ‌تر از صفر باشد.")
        return v

    def clean_start_time(self):
        v = self.cleaned_data["start_time"]
        parts = v.split(":")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise forms.ValidationError("قالب ساعت باید HH:MM باشد.")
        h, m = int(parts[0]), int(parts[1])
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise forms.ValidationError("ساعت معتبر نیست.")
        return f"{h:02d}:{m:02d}"
