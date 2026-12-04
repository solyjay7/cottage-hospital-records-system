from django.urls import path

from . import views

urlpatterns = [
    path("", views.patient_search, name="patient_search"),
    path("new/", views.patient_create, name="patient_create"),
]