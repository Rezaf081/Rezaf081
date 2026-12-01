from django.urls import path

from apps.guarantees import views

urlpatterns = [
    path("", views.guarantee_list, name="guarantees_list"),
    path("<int:pk>/status/", views.guarantee_status, name="guarantee_status"),
]
