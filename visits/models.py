from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from patients.models import Patient


class Visit(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        WITH_DOCTOR = "with_doctor", "With doctor"
        AWAITING_PAYMENT = "awaiting_payment", "Awaiting payment"
        COMPLETED = "completed", "Completed"

    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="visits"
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="doctor_visits",
    )
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="opened_visits",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.WAITING, db_index=True
    )
    complaint = models.TextField(blank=True)
    diagnosis = models.TextField(blank=True)
    treatment = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    opened_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    consulted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_at"]

    def __str__(self):
        return f"Visit {self.pk} - {self.patient.full_name} ({self.status})"


class Bill(models.Model):
    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PART_PAID = "part_paid", "Part paid"
        PAID = "paid", "Paid"

    visit = models.OneToOneField(
        Visit, on_delete=models.CASCADE, related_name="bill"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    payment_status = models.CharField(
        max_length=10,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
        db_index=True,
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_payments",
    )

    @property
    def balance(self):
        return self.amount - self.amount_paid

    def save(self, *args, **kwargs):
        if self.amount_paid <= 0:
            self.payment_status = self.PaymentStatus.UNPAID
        elif self.amount_paid < self.amount:
            self.payment_status = self.PaymentStatus.PART_PAID
        else:
            self.payment_status = self.PaymentStatus.PAID
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Bill for visit {self.visit_id}: {self.payment_status}"