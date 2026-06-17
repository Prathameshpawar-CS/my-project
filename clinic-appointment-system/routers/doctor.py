from datetime import date as date_cls

from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import User, DoctorProfile, DoctorAvailability, Appointment, MedicalRecord
from security import get_current_user

router = APIRouter(prefix="/doctor")
templates = Jinja2Templates(directory="Frontend")

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def guard_doctor(current_user) -> bool:
    return current_user is not None and current_user.role == "doctor"


def get_profile(current_user, db: Session):
    return db.scalars(select(DoctorProfile).where(DoctorProfile.user_id == current_user.id)).first()


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    today = date_cls.today()
    todays_appts = []
    if profile:
        todays_appts = db.scalars(
            select(Appointment)
            .where(Appointment.doctor_id == profile.id, Appointment.appointment_date == today)
            .order_by(Appointment.appointment_time)
        ).all()

    pending_count = len([a for a in todays_appts if a.status == "pending"])

    return templates.TemplateResponse(
        request=request,
        name="doctor/dashboard.html",
        context={
            "current_user": current_user,
            "profile": profile,
            "todays_appts": todays_appts,
            "pending_count": pending_count,
            "today": today,
        },
    )


@router.get("/schedule", response_class=HTMLResponse)
def schedule_page(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    rows = []
    if profile:
        rows = db.scalars(
            select(DoctorAvailability)
            .where(DoctorAvailability.doctor_id == profile.id)
            .order_by(DoctorAvailability.day_of_week)
        ).all()

    return templates.TemplateResponse(
        request=request,
        name="doctor/schedule.html",
        context={"current_user": current_user, "rows": rows, "day_names": DAY_NAMES},
    )


@router.post("/schedule")
def add_schedule(
    day_of_week: int = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    slot_minutes: int = Form(30),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    if profile and start_time < end_time:
        db.add(
            DoctorAvailability(
                doctor_id=profile.id,
                day_of_week=day_of_week,
                start_time=start_time,
                end_time=end_time,
                slot_minutes=slot_minutes,
            )
        )
        db.commit()
    return RedirectResponse(url="/doctor/schedule", status_code=303)


@router.post("/schedule/{row_id}/delete")
def delete_schedule(row_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    row = db.get(DoctorAvailability, row_id)
    if row and profile and row.doctor_id == profile.id:
        db.delete(row)
        db.commit()
    return RedirectResponse(url="/doctor/schedule", status_code=303)


@router.get("/appointments", response_class=HTMLResponse)
def doctor_appointments(
    request: Request,
    status: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    appts = []
    if profile:
        query = select(Appointment).where(Appointment.doctor_id == profile.id)
        if status:
            query = query.where(Appointment.status == status)
        appts = db.scalars(
            query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
        ).all()

    return templates.TemplateResponse(
        request=request,
        name="doctor/appointments.html",
        context={"current_user": current_user, "appointments": appts, "selected_status": status},
    )


@router.post("/appointments/{appointment_id}/status")
def update_status(
    appointment_id: int,
    new_status: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    appt = db.get(Appointment, appointment_id)
    if appt and profile and appt.doctor_id == profile.id and new_status in ("confirmed", "completed", "cancelled"):
        appt.status = new_status
        db.commit()
    return RedirectResponse(url="/doctor/appointments", status_code=303)


@router.get("/appointments/{appointment_id}/record", response_class=HTMLResponse)
def record_form(
    request: Request,
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    appt = db.get(Appointment, appointment_id)
    if not appt or not profile or appt.doctor_id != profile.id:
        return RedirectResponse(url="/doctor/appointments", status_code=303)

    existing = db.scalars(select(MedicalRecord).where(MedicalRecord.appointment_id == appointment_id)).first()

    return templates.TemplateResponse(
        request=request,
        name="doctor/add_record.html",
        context={"current_user": current_user, "appointment": appt, "existing": existing},
    )


@router.post("/appointments/{appointment_id}/record")
def save_record(
    appointment_id: int,
    diagnosis: str = Form(...),
    prescription: str = Form(""),
    notes: str = Form(""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    appt = db.get(Appointment, appointment_id)
    if not appt or not profile or appt.doctor_id != profile.id:
        return RedirectResponse(url="/doctor/appointments", status_code=303)

    existing = db.scalars(select(MedicalRecord).where(MedicalRecord.appointment_id == appointment_id)).first()
    if existing:
        existing.diagnosis = diagnosis
        existing.prescription = prescription
        existing.notes = notes
    else:
        db.add(
            MedicalRecord(
                appointment_id=appointment_id,
                patient_id=appt.patient_id,
                doctor_id=profile.id,
                diagnosis=diagnosis,
                prescription=prescription,
                notes=notes,
            )
        )
        appt.status = "completed"
    db.commit()
    return RedirectResponse(url="/doctor/appointments", status_code=303)


@router.get("/patients", response_class=HTMLResponse)
def doctor_patients(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_doctor(current_user):
        return RedirectResponse(url="/login", status_code=303)

    profile = get_profile(current_user, db)
    patients = []
    if profile:
        appts = db.scalars(select(Appointment).where(Appointment.doctor_id == profile.id)).all()
        seen_ids = set()
        for a in appts:
            if a.patient_id not in seen_ids:
                seen_ids.add(a.patient_id)
                patients.append(a.patient)

    return templates.TemplateResponse(
        request=request,
        name="doctor/patients.html",
        context={"current_user": current_user, "patients": patients},
    )
