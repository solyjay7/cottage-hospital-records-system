from datetime import timedelta
from django.db.models.functions import Lower, TruncDate
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, F, Min, Q, Sum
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


def waiting_in_order():
    """Everyone waiting for a doctor, longest wait first."""
    return (
        Visit.objects.select_related("patient")
        .filter(status=Visit.Status.WAITING)
        .order_by("opened_at", "id")
    )


@role_required(User.Role.DOCTOR)
def doctor_queue(request):
    waiting = list(waiting_in_order())
    mine = (
        Visit.objects.select_related("patient")
        .filter(status=Visit.Status.WITH_DOCTOR, doctor=request.user)
        .order_by("opened_at")
    )
    return render(
        request,
        "visits/doctor_queue.html",
        {
            "waiting": waiting,
            "mine": mine,
            "next_visit": waiting[0] if waiting else None,
        },
    )


@role_required(User.Role.DOCTOR)
@require_POST
def visit_take(request, visit_id):
    if not Visit.objects.filter(pk=visit_id, status=Visit.Status.WAITING).exists():
        messages.warning(request, "That patient has already been taken by another doctor.")
        return redirect("doctor_queue")

    next_visit = waiting_in_order().first()
    if next_visit.pk != visit_id:
        messages.warning(
            request,
            f"Please see patients in order. {next_visit.patient.full_name} "
            "has been waiting longer and is next.",
        )
        return redirect("doctor_queue")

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
                    visit.consulted_at = timezone.now()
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


@role_required(User.Role.CASHIER)
def cashier_queue(request):
    awaiting = (
        Visit.objects.select_related("patient", "doctor", "bill")
        .filter(status=Visit.Status.AWAITING_PAYMENT)
        .order_by(F("consulted_at").asc(nulls_last=True), "opened_at", "id")
    )
    outstanding_qs = Bill.objects.select_related("visit__patient").filter(
        visit__status=Visit.Status.COMPLETED,
        payment_status__in=[Bill.PaymentStatus.UNPAID, Bill.PaymentStatus.PART_PAID],
    )
    outstanding_total = (
        outstanding_qs.aggregate(total=Sum(F("amount") - F("amount_paid")))["total"] or 0
    )
    return render(
        request,
        "visits/cashier_queue.html",
        {
            "awaiting": awaiting,
            "outstanding": outstanding_qs.order_by("-visit__opened_at")[:50],
            "outstanding_count": outstanding_qs.count(),
            "outstanding_total": outstanding_total,
        },
    )


@role_required(User.Role.CASHIER)
def visit_payment(request, visit_id):
    visit = get_object_or_404(
        Visit.objects.select_related("patient", "bill"),
        pk=visit_id,
        bill__isnull=False,
        status__in=[Visit.Status.AWAITING_PAYMENT, Visit.Status.COMPLETED],
    )
    bill = visit.bill
    if bill.balance <= 0:
        messages.info(request, "That bill is already fully paid.")
        return redirect("cashier_queue")

    error = ""
    amount_raw = ""
    if request.method == "POST":
        amount_raw = request.POST.get("amount", "").replace(",", "").strip()
        try:
            amount = Decimal(amount_raw).quantize(Decimal("0.01"))
        except InvalidOperation:
            amount = None

        if amount is None or amount <= 0:
            error = "Enter the amount received in naira, for example 5000."
        else:
            with transaction.atomic():
                bill = Bill.objects.select_for_update().get(pk=bill.pk)
                if amount > bill.balance:
                    error = f"That is more than the balance of ₦{bill.balance:,.2f}."
                else:
                    bill.amount_paid += amount
                    bill.paid_at = timezone.now()
                    bill.received_by = request.user
                    bill.save()
                    paid_in_full = bill.balance <= 0
                    close_visit = paid_in_full or request.POST.get("close_visit")
                    if close_visit and visit.status == Visit.Status.AWAITING_PAYMENT:
                        visit.status = Visit.Status.COMPLETED
                        visit.completed_at = timezone.now()
                        visit.save()

        if not error:
            if paid_in_full:
                messages.success(
                    request,
                    f"₦{amount:,.2f} received from {visit.patient.full_name}. Bill fully paid.",
                )
            else:
                messages.success(
                    request,
                    f"₦{amount:,.2f} received from {visit.patient.full_name}. "
                    f"Balance remaining: ₦{bill.balance:,.2f}.",
                )
            return redirect("cashier_queue")

    return render(
        request,
        "visits/payment.html",
        {
            "visit": visit,
            "bill": bill,
            "error": error,
            "amount": amount_raw or f"{bill.balance:.2f}",
        },
    )


def percent_change(current, previous):
    """Return {'pct': 12, 'up': True}, or None when there is nothing to compare with."""
    if not previous:
        return None
    pct = round((float(current) - float(previous)) * 100 / float(previous))
    return {"pct": abs(pct), "up": pct >= 0}


def describe_series(series):
    peak = max(series, key=lambda s: s["value"])
    return {
        "peak_value": peak["value"],
        "peak_day": peak["day"],
        "average": sum(s["value"] for s in series) / len(series),
    }


@role_required(User.Role.ADMIN)
def dashboard(request):
    try:
        days = int(request.GET.get("days", 30))
    except ValueError:
        days = 30
    if days not in (7, 30, 90):
        days = 30

    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    prev_start = start - timedelta(days=days)
    day_list = [start + timedelta(days=i) for i in range(days)]

    period_visits = Visit.objects.filter(opened_at__date__gte=start)
    period_bills = Bill.objects.filter(paid_at__date__gte=start)

    visits_by_day = {
        row["day"]: row["n"]
        for row in period_visits.annotate(day=TruncDate("opened_at"))
        .values("day")
        .annotate(n=Count("id"))
        .order_by("day")
    }
    revenue_by_day = {
        row["day"]: row["total"]
        for row in period_bills.annotate(day=TruncDate("paid_at"))
        .values("day")
        .annotate(total=Sum("amount_paid"))
        .order_by("day")
    }

    def build_series(data, zero):
        values = [data.get(d, zero) for d in day_list]
        peak = max(values) or 1
        return [
            {"day": d, "value": v, "pct": max(round(v * 100 / peak), 2) if v else 0}
            for d, v in zip(day_list, values)
        ]

    visit_series = build_series(visits_by_day, 0)
    revenue_series = build_series(revenue_by_day, Decimal("0"))

    top_diagnoses = list(
        period_visits.filter(
            status__in=[Visit.Status.AWAITING_PAYMENT, Visit.Status.COMPLETED]
        )
        .exclude(diagnosis="")
        .annotate(dx=Lower("diagnosis"))
        .values("dx")
        .annotate(n=Count("id"))
        .order_by("-n")[:8]
    )
    top_peak = top_diagnoses[0]["n"] if top_diagnoses else 1
    for row in top_diagnoses:
        row["label"] = row["dx"].capitalize()
        row["pct"] = round(row["n"] * 100 / top_peak)

    outstanding_qs = Bill.objects.filter(
        visit__status=Visit.Status.COMPLETED,
        payment_status__in=[Bill.PaymentStatus.UNPAID, Bill.PaymentStatus.PART_PAID],
    )
    outstanding_total = (
        outstanding_qs.aggregate(t=Sum(F("amount") - F("amount_paid")))["t"] or 0
    )

    open_counts = {
        row["status"]: row["n"]
        for row in Visit.objects.exclude(status=Visit.Status.COMPLETED)
        .values("status")
        .annotate(n=Count("id"))
        .order_by()
    }
    live = {s: open_counts.get(s, 0) for s in Visit.Status.values}

    visits_total = period_visits.count()
    new_patients = Patient.objects.filter(created_at__date__gte=start).count()
    collected = period_bills.aggregate(t=Sum("amount_paid"))["t"] or Decimal("0")

    # Only compare with the previous period if we have data going back that far.
    first_visit = Visit.objects.aggregate(first=Min("opened_at"))["first"]
    has_history = (
        bool(first_visit) and timezone.localtime(first_visit).date() <= prev_start
    )
    visits_change = collected_change = patients_change = None
    if has_history:
        prev_visit_count = Visit.objects.filter(
            opened_at__date__gte=prev_start, opened_at__date__lt=start
        ).count()
        prev_collected = (
            Bill.objects.filter(paid_at__date__gte=prev_start, paid_at__date__lt=start)
            .aggregate(t=Sum("amount_paid"))["t"]
            or 0
        )
        prev_patient_count = Patient.objects.filter(
            created_at__date__gte=prev_start, created_at__date__lt=start
        ).count()
        visits_change = percent_change(visits_total, prev_visit_count)
        collected_change = percent_change(collected, prev_collected)
        patients_change = percent_change(new_patients, prev_patient_count)

    context = {
        "days": days,
        "start": start,
        "today": today,
        "visits_total": visits_total,
        "new_patients": new_patients,
        "collected": collected,
        "outstanding_total": outstanding_total,
        "outstanding_count": outstanding_qs.count(),
        "live": live,
        "visit_series": visit_series,
        "revenue_series": revenue_series,
        "visit_stats": describe_series(visit_series),
        "revenue_stats": describe_series(revenue_series),
        "top_diagnoses": top_diagnoses,
        "has_history": has_history,
        "visits_change": visits_change,
        "collected_change": collected_change,
        "patients_change": patients_change,
    }
    return render(request, "visits/dashboard.html", context)