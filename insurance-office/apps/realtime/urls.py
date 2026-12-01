from django.urls import path

from apps.realtime import views

urlpatterns = [
    path("", views.events_stream, name="events_stream"),
    path("alarm/", views.alarm_partial, name="alarm_partial"),
]
