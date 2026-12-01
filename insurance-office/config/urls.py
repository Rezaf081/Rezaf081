"""مسیرهای اصلی پروژه."""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from apps.core.health import healthz
from apps.core.csrf_debug import csrf_debug_token

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("dev/csrf/", csrf_debug_token, name="csrf_debug_token"),
    path("admin/", admin.site.urls),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="login"), name="logout"),
    path("app/", include("apps.core.urls")),
    path("", include("apps.core.urls_root")),
]
