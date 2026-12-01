from django.urls import path

from apps.backups import views

urlpatterns = [
    path("backups/", views.backup_settings, name="settings_backups"),
    path("backups/create/", views.backup_create, name="settings_backup_create"),
    path("backups/<int:pk>/download/", views.backup_download, name="settings_backup_download"),
    path("backups/<int:pk>/restore/", views.backup_restore, name="settings_backup_restore"),
]
