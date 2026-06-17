"""
Automated appointment reminders.

A background job scans for appointments happening within the next 24 hours
that have not been reminded yet, and "sends" a reminder. Right now that just
means printing to the console + flagging the row, which is enough to prove
the automation works end-to-end without needing real SMTP/SMS credentials.

To wire this up to a real channel in production, replace the body of
`send_due_reminders` with a call to e.g.:
  - smtplib / an email API (SendGrid, SES) using patient.email
  - Twilio / an SMS gateway using patient.phone
"""
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from database import SessionLocal
from models import Appointment

scheduler = BackgroundScheduler()


def send_due_reminders():
    db = SessionLocal()
    try:
        now = datetime.now()
        window_end = now + timedelta(hours=24)

        candidates = db.scalars(
            select(Appointment).where(
                Appointment.status.in_(["pending", "confirmed"]),
                Appointment.reminded == False,  # noqa: E712
            )
        ).all()

        for appt in candidates:
            appt_dt = datetime.combine(
                appt.appointment_date,
                datetime.strptime(appt.appointment_time, "%H:%M").time(),
            )
            if now <= appt_dt <= window_end:
                patient_name = appt.patient.name if appt.patient else f"#{appt.patient_id}"
                doctor_name = appt.doctor.user.name if appt.doctor else f"#{appt.doctor_id}"
                print(
                    f"[REMINDER] {patient_name}: your appointment with Dr. {doctor_name} "
                    f"is on {appt.appointment_date} at {appt.appointment_time}."
                )
                appt.reminded = True

        db.commit()
    finally:
        db.close()


def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(
            send_due_reminders,
            trigger="interval",
            minutes=5,
            id="appointment_reminders",
            replace_existing=True,
        )
        scheduler.start()
