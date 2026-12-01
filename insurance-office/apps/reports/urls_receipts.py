from django.urls import path

from apps.reports import views

urlpatterns = [
    path("<int:pk>/print/", views.receipt_print, name="receipt_print"),
]
