from django.contrib import admin

from .models import Bill, Visit


class BillInline(admin.StackedInline):
    model = Bill
    extra = 0


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = ("id", "patient", "doctor", "status", "opened_at")
    list_filter = ("status",)
    inlines = [BillInline]


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ("visit", "amount", "amount_paid", "payment_status")