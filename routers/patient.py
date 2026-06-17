from datetime import date as date_cls, datetime, timedelta

from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import User, DoctorProfile, DoctorAvailability, Appointment, MedicalRecord
from security import get_current_user

router = APIRouter(prefix="/patient")
templates = Jinja2Templates(directory="Frontend")


def guard_patient(current_user) -> bool:
    return current_user is not None and current_user.role == "patient"


def generate_slots(start_time: str, end_time: str, slot_minutes: int) -> list[str]:
    slots = []
    t = datetime.strptime(start_time, "%H:%M")
    end = datetime.strptime(end_time, "%H:%M")
    while t + timedelta(minutes=slot_minutes) <= end:
        slots.append(t.strftime("%H:%M"))
        t += timedelta(minutes=slot_minutes)
    return slots


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    today = date_cls.today()
    upcoming = db.scalars(
        select(Appointment)
        .where(
            Appointment.patient_id == current_user.id,
            Appointment.appointment_date >= today,
            Appointment.status.in_(["pending", "confirmed"]),
        )
        .order_by(Appointment.appointment_date, Appointment.appointment_time)
    ).all()

    soon_cutoff = today + timedelta(days=1)
    reminder = next((a for a in upcoming if a.appointment_date <= soon_cutoff), None)

    all_appts = db.scalars(select(Appointment).where(Appointment.patient_id == current_user.id)).all()
    completed_count = len([a for a in all_appts if a.status == "completed"])

    return templates.TemplateResponse(
        request=request,
        name="patient/dashboard.html",
        context={
            "current_user": current_user,
            "upcoming": upcoming[:5],
            "reminder": reminder,
            "total_appointments": len(all_appts),
            "completed_count": completed_count,
        },
    )


@router.get("/doctors", response_class=HTMLResponse)
def doctors_list(
    request: Request,
    specialization: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    doctors = db.scalars(select(DoctorProfile)).all()
    specializations = sorted({d.specialization for d in doctors})
    if specialization:
        doctors = [d for d in doctors if d.specialization == specialization]

    return templates.TemplateResponse(
        request=request,
        name="patient/doctors.html",
        context={
            "current_user": current_user,
            "doctors": doctors,
            "specializations": specializations,
            "selected_specialization": specialization,
        },
    )


@router.get("/book/{doctor_id}", response_class=HTMLResponse)
def book_page(
    request: Request,
    doctor_id: int,
    selected_date: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    doctor = db.get(DoctorProfile, doctor_id)
    if not doctor:
        return RedirectResponse(url="/patient/doctors", status_code=303)

    if selected_date:
        try:
            chosen_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
        except ValueError:
            chosen_date = date_cls.today() + timedelta(days=1)
    else:
        chosen_date = date_cls.today() + timedelta(days=1)

    weekday = chosen_date.weekday()  # 0=Monday ... 6=Sunday
    availability_rows = db.scalars(
        select(DoctorAvailability).where(
            DoctorAvailability.doctor_id == doctor_id,
            DoctorAvailability.day_of_week == weekday,
        )
    ).all()

    all_slots: list[str] = []
    for row in availability_rows:
        all_slots.extend(generate_slots(row.start_time, row.end_time, row.slot_minutes))

    booked = db.scalars(
        select(Appointment).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == chosen_date,
            Appointment.status.in_(["pending", "confirmed"]),
        )
    ).all()
    booked_times = {a.appointment_time for a in booked}

    is_past = chosen_date < date_cls.today()
    available_slots = [] if is_past else sorted(set(all_slots) - booked_times)

    return templates.TemplateResponse(
        request=request,
        name="patient/book.html",
        context={
            "current_user": current_user,
            "doctor": doctor,
            "selected_date": chosen_date.isoformat(),
            "available_slots": available_slots,
            "min_date": date_cls.today().isoformat(),
            "has_any_availability": len(doctor.availability) > 0,
        },
    )


@router.post("/book/{doctor_id}")
def book_submit(
    doctor_id: int,
    appointment_date: str = Form(...),
    appointment_time: str = Form(...),
    reason: str = Form(""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    chosen_date = datetime.strptime(appointment_date, "%Y-%m-%d").date()

    clash = db.scalars(
        select(Appointment).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == chosen_date,
            Appointment.appointment_time == appointment_time,
            Appointment.status.in_(["pending", "confirmed"]),
        )
    ).first()
    if clash:
        # Someone else took the slot first - bounce back to the booking page.
        return RedirectResponse(
            url=f"/patient/book/{doctor_id}?selected_date={appointment_date}", status_code=303
        )

    db.add(
        Appointment(
            patient_id=current_user.id,
            doctor_id=doctor_id,
            appointment_date=chosen_date,
            appointment_time=appointment_time,
            reason=reason,
            status="pending",
        )
    )
    db.commit()
    return RedirectResponse(url="/patient/appointments", status_code=303)


@router.get("/appointments", response_class=HTMLResponse)
def my_appointments(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    appts = db.scalars(
        select(Appointment)
        .where(Appointment.patient_id == current_user.id)
        .order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="patient/appointments.html",
        context={"current_user": current_user, "appointments": appts, "today": date_cls.today()},
    )


@router.post("/appointments/{appointment_id}/cancel")
def cancel_appointment(
    appointment_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    appt = db.get(Appointment, appointment_id)
    if appt and appt.patient_id == current_user.id and appt.status in ("pending", "confirmed"):
        appt.status = "cancelled"
        db.commit()
    return RedirectResponse(url="/patient/appointments", status_code=303)


@router.get("/medical-records", response_class=HTMLResponse)
def medical_records(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_patient(current_user):
        return RedirectResponse(url="/login", status_code=303)

    records = db.scalars(
        select(MedicalRecord)
        .where(MedicalRecord.patient_id == current_user.id)
        .order_by(MedicalRecord.created_at.desc())
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="patient/medical_records.html",
        context={"current_user": current_user, "records": records},
    )
