from django.urls import path

from apps.insurance import views

urlpatterns = [
    path("types/", views.types_manage, name="settings_types"),
    path("companies/", views.companies_manage, name="settings_companies"),
]
