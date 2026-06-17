from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import User, DoctorProfile
from security import get_password_hash, verify_password, create_access_token

router = APIRouter()
templates = Jinja2Templates(directory="Frontend")


@router.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request):
    return templates.TemplateResponse(request=request, name="signup.html")


@router.post("/signup")
def signup_post(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    specialization: str = Form(""),
    qualification: str = Form(""),
    consultation_fee: str = Form(""),
    db: Session = Depends(get_db),
):
    if role not in ("patient", "doctor"):
        role = "patient"

    existing_user = db.scalars(select(User).where(User.email == email)).first()
    if existing_user:
        return templates.TemplateResponse(
            request=request,
            name="signup.html",
            context={"error": "An account with this email already exists."},
        )

    new_user = User(
        name=name,
        email=email,
        phone=phone,
        hashed_password=get_password_hash(password),
        role=role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    if role == "doctor":
        db.add(
            DoctorProfile(
                user_id=new_user.id,
                specialization=specialization or "General Physician",
                qualification=qualification or None,
                consultation_fee=float(consultation_fee) if consultation_fee else None,
            )
        )
        db.commit()

    access_token = create_access_token(data={"sub": new_user.email})
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(key="access_token", value=access_token, httponly=True)
    return response


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")


@router.post("/login")
def login_post(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.scalars(select(User).where(User.email == email)).first()
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": "Invalid email or password."},
        )

    access_token = create_access_token(data={"sub": user.email})
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(key="access_token", value=access_token, httponly=True)
    return response


@router.get("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("access_token")
    return response
