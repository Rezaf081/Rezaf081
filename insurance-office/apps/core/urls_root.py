from django.urls import path

from apps.core.views import root_redirect

urlpatterns = [
    path("", root_redirect),
]
