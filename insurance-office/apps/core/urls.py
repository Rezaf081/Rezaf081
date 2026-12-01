from django.urls import include, path

from apps.core import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("settings/office/", views.office_settings, name="settings_office"),
    path("settings/", include("apps.accounts.urls")),
    path("approvals/", include("apps.approvals.urls")), 
    path("settings/", include("apps.insurance.urls_settings")),
    path("settings/", include("apps.backups.urls")),
    path("customers/", include("apps.customers.urls")),
    path("insurance/", include("apps.insurance.urls")),
    path("installments/", include("apps.commitments.urls")),
    path("cheques/", include("apps.commitments.urls_cheques")),
    path("guarantees/", include("apps.guarantees.urls")),
    path("reports/", include("apps.reports.urls")),
    path("receipts/", include("apps.reports.urls_receipts")),
    path("events/", include("apps.realtime.urls")),
]
