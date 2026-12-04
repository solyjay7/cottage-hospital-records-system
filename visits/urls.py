from django.urls import path

from . import views

urlpatterns = [
    path("today/", views.visit_today, name="visit_today"),
    path("start/<int:patient_id>/", views.visit_start, name="visit_start"),
]