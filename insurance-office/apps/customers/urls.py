from django.urls import path

from apps.customers import views

urlpatterns = [
    path("lookup/", views.lookup_page, name="customer_lookup_page"),
    path("lookup/api/", views.lookup, name="customer_lookup_api"),
    path("lookup/suggest/", views.lookup_suggest, name="customer_lookup_suggest"),
    path("lookup/new-record/", views.prepare_new_record, name="customer_prepare_new_record"),
    path("<int:pk>/", views.customer_detail, name="customer_detail"),
    path("<int:pk>/print/", views.customer_print, name="customer_print"),
]
