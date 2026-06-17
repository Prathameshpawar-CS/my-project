# Meridian Clinic — Appointment Management System

A FastAPI application secured with cookie-based JWT auth for patient registration, doctor scheduling, appointment booking, medical records, and automated reminders. Built in the same style as the reference (cookie JWT, bcrypt, SQLAlchemy 2.0 `Mapped` models, server-rendered Jinja2 templates) but split into modules so it stays maintainable as it grows.

## Setup

```bash
pip install -r requirements.txt --break-system-packages
uvicorn main:app --reload
```

Visit `http://127.0.0.1:8000`. The first request creates `clinic.db` and seeds a default admin account:

- **Email:** `admin@clinic.com`
- **Password:** `admin123`

There's no signup path for admins — that account is auto-created on startup. Patients and doctors sign up themselves via `/signup` and pick their role.

## How the pieces fit together

**Auth** (`routers/auth.py`) — signup and login both issue a JWT in an httponly cookie, exactly like the reference. Doctor signups also create a `DoctorProfile` row in the same request. `security.py` holds the JWT/bcrypt helpers and `get_current_user`, which returns `None` (never raises) so every route can use the same `if not current_user: return RedirectResponse(...)` guard you used in the reference.

**Patients** (`routers/patient.py`) — browse doctors by specialization, pick a date, and see only the time slots that are both within the doctor's published availability and not already booked. Booking re-checks for a clash at submit time too, so two people can't grab the same slot in a race. Patients can cancel their own pending/confirmed visits and read their medical records.

**Doctors** (`routers/doctor.py`) — set weekly availability windows (day, start/end time, slot length in minutes), confirm or cancel pending appointments, and write a diagnosis/prescription/notes once a visit happens. Saving a record automatically flips the appointment to `completed`.

**Admin** (`routers/admin.py`) — read-only oversight: counts on a dashboard, plus full lists of doctors, patients, and appointments with status filtering.

**Reminders** (`scheduler.py`) — an APScheduler background job runs every 5 minutes, finds appointments happening in the next 24 hours that haven't been reminded yet, and currently just prints/logs the reminder and marks `reminded=True`. That's the one deliberately simplified piece — swap the `print()` call for `smtplib`/SendGrid/SES (email) or Twilio (SMS) when you're ready to wire up real notifications. The patient dashboard also surfaces a banner for any visit happening within the next day, independent of the background job.

## Project structure

```
clinic-appointment-system/
├── main.py                  # App setup, lifespan (init_db, seed_admin, scheduler), root redirect
├── database.py               # Engine, SessionLocal, get_db dependency
├── models.py                  # User, DoctorProfile, DoctorAvailability, Appointment, MedicalRecord
├── security.py                 # bcrypt hashing, JWT create/verify, get_current_user
├── scheduler.py                 # APScheduler reminder job
├── requirements.txt
├── routers/
│   ├── auth.py                   # /signup, /login, /logout
│   ├── patient.py                  # /patient/* — dashboard, doctors, book, appointments, records
│   ├── doctor.py                    # /doctor/* — dashboard, schedule, appointments, records, patients
│   └── admin.py                      # /admin/* — dashboard, doctors, patients, appointments
├── static/
│   ├── css/style.css                  # Design tokens + all component styles
│   └── uploads/                        # Reserved for future use (e.g. doctor photos)
└── Frontend/
    ├── base.html                        # Shell layout: sidebar nav for logged-in users, bare for guests
    ├── login.html
    ├── signup.html                       # Role toggle (patient/doctor) with doctor-only fields
    ├── patient/
    │   ├── dashboard.html
    │   ├── doctors.html                   # Specialization filter chips + doctor grid
    │   ├── book.html                       # Date picker + available time-slot grid
    │   ├── appointments.html                # List with cancel action
    │   └── medical_records.html
    ├── doctor/
    │   ├── dashboard.html
    │   ├── schedule.html                  # Add/remove weekly availability windows
    │   ├── appointments.html               # Confirm/cancel, link to add a record
    │   ├── add_record.html                  # Diagnosis/prescription/notes form
    │   └── patients.html
    └── admin/
        ├── dashboard.html
        ├── doctors.html
        ├── patients.html
        └── appointments.html
```

## Notes

- `consultation_fee` is stored as a `Float` (unlike the reference's string `price`), since it's used for display formatting and would need to be numeric for any future calculations (totals, refunds, etc.).
- Route guards return a redirect rather than raising `HTTPException`, matching the reference's inline `if not current_user: return RedirectResponse(...)` pattern throughout.
- The database file is SQLite (`clinic.db`) for easy local setup; swapping the `create_engine` URL in `database.py` is all that's needed to move to Postgres/MySQL later.
