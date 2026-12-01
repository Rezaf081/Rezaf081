from django.urls import path

from apps.commitments import views

urlpatterns = [
    path("", views.cheque_list, name="cheques_list"),
    path("<int:pk>/status/", views.cheque_status, name="cheque_status"),
]
