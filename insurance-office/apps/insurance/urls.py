from django.urls import path

from apps.insurance import views

urlpatterns = [
    path("new/", views.new_record, name="insurance_new"),
    path("types.json", views.types_json, name="insurance_types_json"),
    path("<int:pk>/", views.record_detail, name="record_detail"),
    path("<int:pk>/cancel/", views.record_cancel, name="record_cancel"),
]
