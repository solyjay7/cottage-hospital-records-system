from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("patients/", include("patients.urls")),
    path("visits/", include("visits.urls")),
    path("", include("accounts.urls")),
]