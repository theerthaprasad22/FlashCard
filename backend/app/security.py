import base64
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, Header, HTTPException
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User

ALGORITHM = "HS256"


def _signing_key() -> bytes:
    """The Java app treats app.jwt.secret as a Base64-encoded HMAC key."""
    return base64.b64decode(settings.jwt_secret)


def generate_access_token(email: str, user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": email,
        "userId": str(user_id),
        "iat": now,
        "exp": now + timedelta(milliseconds=settings.jwt_access_expiry_ms),
    }
    return jwt.encode(payload, _signing_key(), algorithm=ALGORITHM)


def is_token_valid(token: str) -> bool:
    try:
        jwt.decode(token, _signing_key(), algorithms=[ALGORITHM])
        return True
    except JWTError:
        return False


def extract_email(token: str) -> str:
    payload = jwt.decode(token, _signing_key(), algorithms=[ALGORITHM])
    return payload["sub"]


def hash_password(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(raw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(raw.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={"status": 401, "error": "Unauthorized", "message": "Authentication required"},
    )


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency equivalent of JwtAuthenticationFilter + UserDetailsServiceImpl."""
    if not authorization or not authorization.startswith("Bearer "):
        raise _unauthorized()

    token = authorization[len("Bearer "):]
    if not is_token_valid(token):
        raise _unauthorized()

    email = extract_email(token)
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise _unauthorized()

    return user
