"""
SQLAlchemy models for the Clinic Appointment Management System.

Tables
------
User              patients, doctors and the admin all live here, told apart by `role`
DoctorProfile     extra info attached to a User with role="doctor"
DoctorAvailability recurring weekly time windows a doctor accepts bookings in
Appointment       a booked slot between a patient and a doctor
MedicalRecord      diagnosis / prescription / notes attached to a completed appointment
"""
from datetime import datetime, date, timezone
from typing import Optional

from sqlalchemy import String, Integer, ForeignKey, Date, Boolean, Text, Float, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    email: Mapped[str] = mapped_column(String(80), unique=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10), default="patient")  # patient | doctor | admin
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    doctor_profile: Mapped[Optional["DoctorProfile"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class DoctorProfile(Base):
    __tablename__ = "doctor_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    specialization: Mapped[str] = mapped_column(String(80))
    qualification: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    consultation_fee: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="doctor_profile")
    availability: Mapped[list["DoctorAvailability"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan"
    )


class DoctorAvailability(Base):
    """A recurring weekly window, e.g. every Monday 09:00-13:00 in 30 min slots."""
    __tablename__ = "doctor_availability"

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctor_profiles.id"))
    day_of_week: Mapped[int] = mapped_column(Integer)  # 0=Monday ... 6=Sunday
    start_time: Mapped[str] = mapped_column(String(5))  # "09:00"
    end_time: Mapped[str] = mapped_column(String(5))    # "17:00"
    slot_minutes: Mapped[int] = mapped_column(Integer, default=30)

    doctor: Mapped["DoctorProfile"] = relationship(back_populates="availability")


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctor_profiles.id"))
    appointment_date: Mapped[date] = mapped_column(Date)
    appointment_time: Mapped[str] = mapped_column(String(5))  # "09:30"
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending|confirmed|completed|cancelled
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reminded: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    patient: Mapped["User"] = relationship()
    doctor: Mapped["DoctorProfile"] = relationship()
    medical_record: Mapped[Optional["MedicalRecord"]] = relationship(
        back_populates="appointment", uselist=False, cascade="all, delete-orphan"
    )


class MedicalRecord(Base):
    __tablename__ = "medical_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), unique=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctor_profiles.id"))
    diagnosis: Mapped[str] = mapped_column(String(255))
    prescription: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    appointment: Mapped["Appointment"] = relationship(back_populates="medical_record")
    patient: Mapped["User"] = relationship()
    doctor: Mapped["DoctorProfile"] = relationship()
