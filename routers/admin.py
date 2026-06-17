from datetime import date as date_cls

from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import User, DoctorProfile, Appointment
from security import get_current_user

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="Frontend")


def guard_admin(current_user) -> bool:
    return current_user is not None and current_user.role == "admin"


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_admin(current_user):
        return RedirectResponse(url="/login", status_code=303)

    today = date_cls.today()
    total_patients = len(db.scalars(select(User).where(User.role == "patient")).all())
    total_doctors = len(db.scalars(select(User).where(User.role == "doctor")).all())
    all_appts = db.scalars(select(Appointment)).all()
    todays_count = len([a for a in all_appts if a.appointment_date == today])
    pending_count = len([a for a in all_appts if a.status == "pending"])

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context={
            "current_user": current_user,
            "total_patients": total_patients,
            "total_doctors": total_doctors,
            "todays_count": todays_count,
            "pending_count": pending_count,
            "total_appointments": len(all_appts),
        },
    )


@router.get("/doctors", response_class=HTMLResponse)
def doctors_list(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_admin(current_user):
        return RedirectResponse(url="/login", status_code=303)

    doctors = db.scalars(select(DoctorProfile)).all()
    return templates.TemplateResponse(
        request=request,
        name="admin/doctors.html",
        context={"current_user": current_user, "doctors": doctors},
    )


@router.get("/patients", response_class=HTMLResponse)
def patients_list(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not guard_admin(current_user):
        return RedirectResponse(url="/login", status_code=303)

    patients = db.scalars(select(User).where(User.role == "patient")).all()
    return templates.TemplateResponse(
        request=request,
        name="admin/patients.html",
        context={"current_user": current_user, "patients": patients},
    )


@router.get("/appointments", response_class=HTMLResponse)
def all_appointments(
    request: Request,
    status: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not guard_admin(current_user):
        return RedirectResponse(url="/login", status_code=303)

    query = select(Appointment)
    if status:
        query = query.where(Appointment.status == status)
    appts = db.scalars(
        query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="admin/appointments.html",
        context={"current_user": current_user, "appointments": appts, "selected_status": status},
    )
