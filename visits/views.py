from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from patients.models import Patient

from .models import Bill, Visit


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


@role_required(User.Role.DOCTOR)
def doctor_queue(request):
    waiting = (
        Visit.objects.select_related("patient")
        .filter(status=Visit.Status.WAITING)
        .order_by("opened_at")
    )
    mine = (
        Visit.objects.select_related("patient")
        .filter(status=Visit.Status.WITH_DOCTOR, doctor=request.user)
        .order_by("opened_at")
    )
    return render(request, "visits/doctor_queue.html", {"waiting": waiting, "mine": mine})


@role_required(User.Role.DOCTOR)
@require_POST
def visit_take(request, visit_id):
    claimed = Visit.objects.filter(
        pk=visit_id, status=Visit.Status.WAITING
    ).update(status=Visit.Status.WITH_DOCTOR, doctor=request.user)
    if not claimed:
        messages.warning(request, "That patient has already been taken by another doctor.")
        return redirect("doctor_queue")
    return redirect("visit_consult", visit_id=visit_id)


@role_required(User.Role.DOCTOR)
def visit_consult(request, visit_id):
    visit = get_object_or_404(
        Visit.objects.select_related("patient"),
        pk=visit_id,
        doctor=request.user,
        status=Visit.Status.WITH_DOCTOR,
    )
    history = (
        visit.patient.visits.exclude(pk=visit.pk)
        .filter(status__in=[Visit.Status.AWAITING_PAYMENT, Visit.Status.COMPLETED])
        .select_related("doctor")
    )

    errors = {}
    amount_raw = ""
    if request.method == "POST":
        visit.complaint = request.POST.get("complaint", "").strip()
        visit.diagnosis = request.POST.get("diagnosis", "").strip()
        visit.treatment = request.POST.get("treatment", "").strip()
        visit.notes = request.POST.get("notes", "").strip()
        action = request.POST.get("action")
        amount_raw = request.POST.get("amount", "").replace(",", "").strip()

        if action == "finish":
            if not visit.diagnosis:
                errors["diagnosis"] = "A diagnosis is required to finish the visit."
            amount = None
            try:
                amount = Decimal(amount_raw)
                if amount <= 0 or amount > Decimal("10000000"):
                    raise InvalidOperation
                amount = amount.quantize(Decimal("0.01"))
            except InvalidOperation:
                errors["amount"] = "Enter the bill amount in naira, for example 8500."

            if not errors:
                with transaction.atomic():
                    visit.status = Visit.Status.AWAITING_PAYMENT
                    visit.save()
                    Bill.objects.update_or_create(visit=visit, defaults={"amount": amount})
                messages.success(
                    request,
                    f"Visit finished for {visit.patient.full_name}. Sent to the cashier.",
                )
                return redirect("doctor_queue")
        else:
            visit.save()
            messages.success(request, "Draft saved.")
            return redirect("visit_consult", visit_id=visit.pk)

    return render(
        request,
        "visits/consult.html",
        {"visit": visit, "history": history, "errors": errors, "amount": amount_raw},
    )