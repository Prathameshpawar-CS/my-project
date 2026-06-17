from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from database import init_db, SessionLocal
from models import User
from security import get_current_user, get_password_hash
from scheduler import start_scheduler
from routers import auth, patient, doctor, admin


def seed_admin():
    """Create a default admin account on first run so there's a way into /admin."""
    db = SessionLocal()
    try:
        existing = db.scalars(select(User).where(User.role == "admin")).first()
        if not existing:
            db.add(
                User(
                    name="Clinic Admin",
                    email="admin@clinic.com",
                    phone="0000000000",
                    hashed_password=get_password_hash("admin123"),
                    role="admin",
                )
            )
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_admin()
    start_scheduler()
    yield


app = FastAPI(title="Meridian Clinic - Appointment Management System", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(auth.router)
app.include_router(patient.router)
app.include_router(doctor.router)
app.include_router(admin.router)


@app.get("/")
def root(current_user: User = Depends(get_current_user)):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)
    if current_user.role == "patient":
        return RedirectResponse(url="/patient/dashboard", status_code=303)
    if current_user.role == "doctor":
        return RedirectResponse(url="/doctor/dashboard", status_code=303)
    if current_user.role == "admin":
        return RedirectResponse(url="/admin/dashboard", status_code=303)
    return RedirectResponse(url="/login", status_code=303)
