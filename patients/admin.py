from django.contrib import admin

from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("patient_number", "full_name", "sex", "phone", "created_at")
    search_fields = ("patient_number", "full_name", "phone")
    readonly_fields = ("patient_number",)