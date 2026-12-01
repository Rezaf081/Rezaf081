from django.urls import path

from apps.reports import views

urlpatterns = [
    path("", views.reports_index, name="reports_index"),
    path("records/", views.records_report, name="reports_records"),
    path("export/", views.export_xlsx, name="reports_export"),
]
