from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .models import User


@login_required
def home(request):
    if request.user.role == User.Role.RECEPTIONIST:
        return redirect("patient_search")
    if request.user.role == User.Role.DOCTOR:
        return redirect("doctor_queue")
    if request.user.role == User.Role.CASHIER:
        return redirect("cashier_queue")
    if request.user.role == User.Role.ADMIN:
        return redirect("dashboard")
    return render(request, "accounts/home.html")