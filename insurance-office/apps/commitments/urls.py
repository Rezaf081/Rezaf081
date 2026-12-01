from django.urls import path

from apps.commitments import views

urlpatterns = [
    path("overdue/", views.overdue_list, name="installments_overdue"),
    path("overdue/print/", views.overdue_print, name="installments_overdue_print"),
    path("<int:pk>/payments/", views.record_payment, name="installment_payment"),
    path("payments/<int:pk>/reverse/", views.reverse_payment, name="payment_reverse"),
]
