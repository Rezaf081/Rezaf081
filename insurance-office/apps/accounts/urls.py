from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("users/", views.user_list, name="settings_users"),
    path("users/new/", views.user_create, name="settings_user_new"),
    path("users/<int:pk>/edit/", views.user_edit, name="settings_user_edit"),
    path("users/<int:pk>/toggle/", views.user_toggle_active, name="settings_user_toggle"),
]
