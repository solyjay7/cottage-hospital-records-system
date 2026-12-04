from django.db.models import Q
from django.shortcuts import render

from accounts.decorators import role_required
from accounts.models import User

from .models import Patient


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def patient_search(request):
    q = request.GET.get("q", "").strip()
    patients = Patient.objects.all()
    if q:
        patients = patients.filter(
            Q(full_name__icontains=q)
            | Q(phone__icontains=q)
            | Q(patient_number__icontains=q)
        )
    patients = patients[:25]
    return render(request, "patients/search.html", {"patients": patients, "q": q})