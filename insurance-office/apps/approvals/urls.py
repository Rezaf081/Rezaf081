from django.urls import path

from apps.approvals import views

urlpatterns = [
    path("", views.inbox, name="approval_inbox"),
    path("<int:pk>/approve/", views.approve, name="approval_approve"),
    path("<int:pk>/reject/", views.reject, name="approval_reject"),
]
