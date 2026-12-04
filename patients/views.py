from django.contrib import messages
from django.db.models import Q
from django.shortcuts import redirect, render
from django.urls import reverse

from accounts.decorators import role_required
from accounts.models import User

from .forms import PatientForm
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


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def patient_create(request):
    duplicates = []
    if request.method == "POST":
        form = PatientForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            matches = Patient.objects.filter(
                Q(phone=data["phone"])
                | Q(full_name__iexact=data["full_name"], date_of_birth=data["date_of_birth"])
            )
            if matches.exists() and not request.POST.get("confirm_duplicate"):
                duplicates = list(matches[:5])
            else:
                patient = form.save(commit=False)
                patient.created_by = request.user
                patient.save()
                messages.success(
                    request,
                    f"{patient.full_name} was registered as {patient.patient_number}.",
                )
                return redirect(f"{reverse('patient_search')}?q={patient.patient_number}")
    else:
        form = PatientForm()
    return render(request, "patients/form.html", {"form": form, "duplicates": duplicates})