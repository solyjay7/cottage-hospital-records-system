from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import User
from patients.models import Patient

from .models import Visit


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def visit_start(request, patient_id):
    patient = get_object_or_404(Patient, pk=patient_id)

    open_visit = patient.visits.exclude(status=Visit.Status.COMPLETED).first()
    if open_visit:
        messages.warning(
            request,
            f"{patient.full_name} already has an open visit "
            f"({open_visit.get_status_display().lower()}).",
        )
        return redirect("visit_today")

    if request.method == "POST":
        Visit.objects.create(
            patient=patient,
            opened_by=request.user,
            complaint=request.POST.get("complaint", "").strip(),
        )
        messages.success(
            request, f"Visit started for {patient.full_name}. They are now waiting for a doctor."
        )
        return redirect("visit_today")

    return render(request, "visits/start.html", {"patient": patient})


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def visit_today(request):
    today = timezone.localdate()
    visits = list(
        Visit.objects.select_related("patient", "doctor").filter(
            Q(opened_at__date=today) | ~Q(status=Visit.Status.COMPLETED)
        )
    )
    counts = {status: 0 for status in Visit.Status.values}
    for visit in visits:
        counts[visit.status] += 1
    return render(request, "visits/today.html", {"visits": visits, "counts": counts})