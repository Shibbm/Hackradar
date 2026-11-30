from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.ratelimit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.db.types import utcnow
from app.models import Role, User, UserPreference
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user.id, user.role_name), user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenOut, status_code=201)
@limiter.limit(settings.RATE_LIMIT_AUTH)
def register(request: Request, data: RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    role = db.scalar(select(Role).where(Role.name == "user"))
    user = User(email=email, full_name=data.full_name.strip(), hashed_password=hash_password(data.password),
                role_id=role.id, last_login_at=utcnow())
    user.preferences = UserPreference(skills=[], preferred_domains=[], preferred_locations=[], preferred_modes=[])
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token(user)


def _authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")
    user.last_login_at = utcnow()
    db.commit()
    return user


@router.post("/login", response_model=TokenOut)
@limiter.limit(settings.RATE_LIMIT_AUTH)
def login(request: Request, data: LoginIn, db: Session = Depends(get_db)):
    return _token(_authenticate(db, data.email, data.password))


@router.post("/token", response_model=TokenOut, include_in_schema=True, summary="OAuth2 form login (Swagger)")
@limiter.limit(settings.RATE_LIMIT_AUTH)
def token(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return _token(_authenticate(db, form.username, form.password))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
