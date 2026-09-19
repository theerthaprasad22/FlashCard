import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.exceptions import EmailAlreadyExistsException, InvalidCredentialsException, InvalidTokenException
from app.models import RefreshToken, User
from app.schemas.auth import AuthResponse, LoginRequest, RefreshRequest, RegisterRequest
from app.security import generate_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issue_token_pair(db: Session, user: User) -> AuthResponse:
    access_token = generate_access_token(user.email, user.id)
    raw_refresh_token = str(uuid.uuid4())

    refresh_token = RefreshToken(
        user_id=user.id,
        token=raw_refresh_token,
        expires_at=datetime.utcnow() + timedelta(milliseconds=settings.jwt_refresh_expiry_ms),
    )
    db.add(refresh_token)
    db.commit()

    return AuthResponse(accessToken=access_token, refreshToken=raw_refresh_token, email=user.email)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.email == request.email).first() is not None
    if exists:
        raise EmailAlreadyExistsException(request.email)

    user = User(email=request.email, password_hash=hash_password(request.password))
    db.add(user)
    db.commit()
    db.refresh(user)

    return _issue_token_pair(db, user)


@router.post("/login", response_model=AuthResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == request.email).first()
    if user is None or not verify_password(request.password, user.password_hash):
        raise InvalidCredentialsException()

    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked == False  # noqa: E712
    ).update({"revoked": True})
    db.commit()

    return _issue_token_pair(db, user)


@router.post("/refresh", response_model=AuthResponse)
def refresh(request: RefreshRequest, db: Session = Depends(get_db)):
    stored = db.query(RefreshToken).filter(RefreshToken.token == request.refreshToken).first()
    if stored is None:
        raise InvalidTokenException("Refresh token not found")

    if not stored.is_valid():
        raise InvalidTokenException("Refresh token is expired or revoked")

    stored.revoked = True
    db.commit()

    user = db.query(User).filter(User.id == stored.user_id).first()
    return _issue_token_pair(db, user)
