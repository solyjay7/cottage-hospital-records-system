# Cottage Hospital: Patient Records System (Demo)

A web-based hospital records system that replaces paper patient files. It follows a patient from the front desk, to the doctor, to the cashier, and gives the owner a live dashboard.

> This is a demonstration project. All patients, staff and figures are fictional sample data.

## Features

- **Role-based access:** separate screens for receptionist, doctor, cashier and admin. Staff only see what their job needs (for example, cashiers never see medical notes).
- **Patient registration:** automatic unique patient numbers (PT-00001), input validation, and a warning when a patient looks already registered.
- **Fast search** by name, phone number or patient number.
- **Fair queues:** patients are seen first come, first served. Doctors can only take the next patient in line, and the cashier's list is ordered by when the doctor finished.
- **Consultation page:** the patient's full visit history beside a form for diagnosis, treatment and notes.
- **Billing:** full and part payments, outstanding balances, and a bill status that updates automatically.
- **Admin dashboard:** money collected, balances owed, visits, new patients, period-over-period comparison, daily charts and the most common diagnoses.
- **Responsive design:** works on laptops, tablets and phones.
- **Demo data generator:** one command creates hundreds of realistic sample patients and visits.

## Screenshots

![Login](docs/screenshots/login.png)
![Patient search](docs/screenshots/patient-search.png)
![Doctor's queue](docs/screenshots/doctor-queue.png)
![Cashier](docs/screenshots/cashier.png)
![Dashboard](docs/screenshots/dashboard.png)

## Built with

Python, Django, SQLite, HTML and CSS. The charts are plain HTML and CSS, so the app works without an internet connection.

## Run it locally (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
python manage.py runserver
```

Then open http://127.0.0.1:8000 in your browser.

After creating your superuser, sign in at `/admin`, open your user and set its **Role** to **Admin** so you land on the dashboard.

## Demo accounts

Created by `python manage.py seed_demo`:

| Username | Role |
|---|---|
| amina.bello | Receptionist |
| dr.ibrahim | Doctor |
| dr.ngozi | Doctor |
| cashier.ruth | Cashier |

The password for all four is `demo12345`. These accounts are for local demonstration only.

To rebuild the sample data at any time: `python manage.py seed_demo --reset`

## Status

Development settings only. This version is not configured for production use.

## Author

Built by Solomon Joseph, SolyJay Analytics & IT Solutions.
LinkedIn: [linkedin.com/in/joseph-solomon-ab4123367](https://linkedin.com/in/joseph-solomon-ab4123367)