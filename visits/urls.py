from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("today/", views.visit_today, name="visit_today"),
    path("start/<int:patient_id>/", views.visit_start, name="visit_start"),
    path("queue/", views.doctor_queue, name="doctor_queue"),
    path("<int:visit_id>/take/", views.visit_take, name="visit_take"),
    path("<int:visit_id>/consult/", views.visit_consult, name="visit_consult"),
    path("payments/", views.cashier_queue, name="cashier_queue"),
    path("<int:visit_id>/pay/", views.visit_payment, name="visit_payment"),
]