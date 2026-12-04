import re
from datetime import date

from django import forms
from django.core.exceptions import ValidationError

from .models import Patient

PHONE_PATTERN = re.compile(r"\+?\d{10,14}")


def clean_phone_number(value):
    digits = re.sub(r"[\s\-]", "", value)
    if not PHONE_PATTERN.fullmatch(digits):
        raise ValidationError("Enter a valid phone number, for example 08031234567.")
    return digits


class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = [
            "full_name", "sex", "date_of_birth", "phone", "address",
            "next_of_kin_name", "next_of_kin_phone",
        ]
        labels = {
            "full_name": "Full name",
            "date_of_birth": "Date of birth",
            "phone": "Phone number",
            "next_of_kin_name": "Next of kin (name)",
            "next_of_kin_phone": "Next of kin (phone)",
        }
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "full_name": forms.TextInput(attrs={"placeholder": "e.g. Aisha Bello", "autofocus": True}),
            "phone": forms.TextInput(attrs={"placeholder": "e.g. 08031234567"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date_of_birth"].widget.attrs["max"] = date.today().isoformat()

    def clean_full_name(self):
        return " ".join(self.cleaned_data["full_name"].split())

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        if dob > date.today():
            raise ValidationError("Date of birth can't be in the future.")
        return dob

    def clean_phone(self):
        return clean_phone_number(self.cleaned_data["phone"])

    def clean_next_of_kin_phone(self):
        value = self.cleaned_data.get("next_of_kin_phone", "")
        return clean_phone_number(value) if value else value