"""
Security helpers: password hashing (bcrypt) and JWT issuing/verification.

The token is stored in an httponly cookie ("access_token") rather than sent
via an Authorization header, so plain HTML <form> posts from the browser
stay authenticated without any client-side JS. get_current_user is the one
guard every protected route depends on.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Request, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import User

# In production, load this from an environment variable / secrets manager.
SECRET_KEY = "clinic_super_secret_key_change_in_production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 120


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # bcrypt has a 72 byte input limit
    return bcrypt.checkpw(plain_password.encode("utf-8")[:72], hashed_password.encode("utf-8"))


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            return None
    except jwt.InvalidTokenError:
        return None

    return db.scalars(select(User).where(User.email == email)).first()
