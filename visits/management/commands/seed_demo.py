import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from patients.models import Patient
from visits.models import Bill, Visit

PATIENT_COUNT = 250
PASSWORD = "demo12345"

STAFF = [
    ("amina.bello", "Amina", "Bello", "receptionist"),
    ("dr.ibrahim", "Ibrahim", "Yerima", "doctor"),
    ("dr.ngozi", "Ngozi", "Okafor", "doctor"),
    ("cashier.ruth", "Ruth", "Danladi", "cashier"),
]

MALE = [
    "Musa", "Ibrahim", "Abubakar", "Usman", "Yusuf", "Sani", "Aliyu", "Bala",
    "Garba", "Isa", "Mohammed", "Adamu", "Kabiru", "Danjuma", "Emeka",
    "Chukwudi", "Tunde", "Segun", "Femi", "Samuel", "John", "Peter", "David",
    "Daniel", "Ahmad", "Bukar", "Modu", "Lawan",
]
FEMALE = [
    "Aisha", "Fatima", "Hauwa", "Zainab", "Maryam", "Amina", "Hadiza",
    "Khadija", "Halima", "Rakiya", "Binta", "Asabe", "Blessing", "Ngozi",
    "Chioma", "Folake", "Ruth", "Esther", "Mary", "Sarah", "Rahila", "Kaka",
    "Yagana", "Jummai",
]
SURNAMES = [
    "Bello", "Abdullahi", "Musa", "Ibrahim", "Usman", "Garba", "Sani",
    "Adamu", "Yakubu", "Mohammed", "Bukar", "Lawan", "Okafor", "Eze",
    "Adeyemi", "Ogunleye", "Balogun", "Danladi", "Yerima", "Kolo", "Mala",
    "Abba", "Tijani", "Suleiman", "Haruna", "Ali",
]
TOWNS = ["Damaturu", "Potiskum", "Gashua", "Nguru", "Geidam", "Bade"]
STREETS = ["Market Road", "Hospital Road", "Station Road", "Kano Road", "Maiduguri Road"]
PREFIXES = ["0803", "0806", "0810", "0813", "0816", "0703", "0706", "0802", "0805", "0907"]

# complaint, diagnosis, treatment, price in naira, how common
CASES = [
    ("Fever, headache and body pains", "Malaria",
     "Artemether-lumefantrine, paracetamol", 8500, 30),
    ("Fever, stomach pain and weakness", "Typhoid fever",
     "Ciprofloxacin, fluids, rest", 12000, 14),
    ("Headache and dizziness", "Hypertension",
     "Amlodipine, reduce salt intake", 10000, 12),
    ("Cough, catarrh and sore throat", "Upper respiratory infection",
     "Amoxicillin, cough syrup", 7000, 14),
    ("Loose stools and vomiting", "Gastroenteritis",
     "Oral rehydration salts, zinc, metronidazole", 6500, 8),
    ("Painful urination", "Urinary tract infection",
     "Nitrofurantoin, increase water intake", 9000, 7),
    ("Excessive thirst and tiredness", "Diabetes review",
     "Metformin, diet advice", 11000, 5),
    ("Itching and skin rash", "Skin infection",
     "Topical antifungal, antihistamine", 6000, 4),
    ("Joint and back pain", "Arthritis",
     "Diclofenac, physiotherapy advice", 8000, 4),
    ("Tiredness and pale eyes", "Anaemia",
     "Iron and folic acid tablets", 7500, 2),
]


class Command(BaseCommand):
    help = "Fill the database with fake demo staff, patients, visits and bills."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Delete existing patients and visits first.")

    def phone(self):
        return random.choice(PREFIXES) + "".join(random.choices("0123456789", k=7))

    def make_staff(self):
        staff = {"receptionist": [], "doctor": [], "cashier": []}
        for username, first, last, role in STAFF:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "role": role},
            )
            if created:
                user.set_password(PASSWORD)
                user.save()
            staff[role].append(user)
        return staff

    def handle(self, *args, **options):
        random.seed(42)

        if options["reset"]:
            Visit.objects.all().delete()
            Patient.objects.all().delete()
        elif Patient.objects.exists():
            self.stdout.write(self.style.WARNING(
                "Patients already exist. Run with --reset to start over."))
            return

        staff = self.make_staff()
        receptionist = staff["receptionist"][0]
        doctors = staff["doctor"]
        cashier = staff["cashier"][0]

        patients = []
        for _ in range(PATIENT_COUNT):
            sex = random.choice(["male", "female"])
            first = random.choice(MALE if sex == "male" else FEMALE)
            last = random.choice(SURNAMES)
            kin_first = random.choice(MALE + FEMALE)
            patients.append(Patient.objects.create(
                full_name=f"{first} {last}",
                sex=sex,
                date_of_birth=date.today() - timedelta(days=random.randint(30, 80 * 365)),
                phone=self.phone(),
                address=f"{random.randint(1, 60)} {random.choice(STREETS)}, {random.choice(TOWNS)}",
                next_of_kin_name=f"{kin_first} {last}",
                next_of_kin_phone=self.phone(),
                created_by=receptionist,
            ))

        now = timezone.localtime()
        weights = [case[4] for case in CASES]
        visit_total = 0

        for patient in patients:
            count = random.choices([1, 2, 3, 4], [50, 28, 15, 7])[0]
            days_ago = sorted(random.sample(range(1, 121), count), reverse=True)
            first_visit = None

            for d in days_ago:
                opened = (now - timedelta(days=d)).replace(
                    hour=random.randint(8, 16), minute=random.randint(0, 59),
                    second=0, microsecond=0)
                complaint, diagnosis, treatment, price, _ = random.choices(CASES, weights=weights)[0]
                visit = Visit.objects.create(
                    patient=patient,
                    doctor=random.choice(doctors),
                    opened_by=receptionist,
                    status=Visit.Status.COMPLETED,
                    complaint=complaint,
                    diagnosis=diagnosis,
                    treatment=treatment,
                    opened_at=opened,
                    completed_at=opened + timedelta(minutes=random.randint(30, 150)),
                )
                amount = Decimal(price + random.choice([0, 500, 1000, 1500]))
                roll = random.random()
                if roll < 0.78:
                    paid = amount
                elif roll < 0.90:
                    paid = (amount / 2).quantize(Decimal("0.01"))
                else:
                    paid = Decimal("0.00")
                Bill.objects.create(
                    visit=visit,
                    amount=amount,
                    amount_paid=paid,
                    received_by=cashier if paid > 0 else None,
                    paid_at=visit.completed_at if paid > 0 else None,
                )
                visit_total += 1
                first_visit = first_visit or opened

            Patient.objects.filter(pk=patient.pk).update(
                created_at=first_visit - timedelta(minutes=random.randint(5, 30)))

        stages = [Visit.Status.WAITING, Visit.Status.WAITING,
                  Visit.Status.WITH_DOCTOR, Visit.Status.WITH_DOCTOR,
                  Visit.Status.AWAITING_PAYMENT, Visit.Status.AWAITING_PAYMENT]
        for patient, stage in zip(random.sample(patients, len(stages)), stages):
            complaint, diagnosis, treatment, price, _ = random.choices(CASES, weights=weights)[0]
            visit = Visit(
                patient=patient,
                opened_by=receptionist,
                status=stage,
                complaint=complaint,
                opened_at=now - timedelta(minutes=random.randint(10, 180)),
            )
            if stage != Visit.Status.WAITING:
                visit.doctor = random.choice(doctors)
            if stage == Visit.Status.AWAITING_PAYMENT:
                visit.diagnosis = diagnosis
                visit.treatment = treatment
            visit.save()
            if stage == Visit.Status.AWAITING_PAYMENT:
                Bill.objects.create(visit=visit, amount=Decimal(price))
            visit_total += 1

        self.stdout.write(self.style.SUCCESS(
            f"Created {len(patients)} patients and {visit_total} visits."))
        self.stdout.write(f"Demo staff password: {PASSWORD}")