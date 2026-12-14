"""
AuthService -> FR-PR-06 (Registration), FR-PL-07 (Login), UC-04, plus
account self-service (profile, password, data export, deletion).

Access tokens are short-lived JWTs returned in the body; refresh tokens are
opaque, rotated on every use, and kept in an httpOnly cookie so page scripts
can never read them (SDD §11 Session Hijack mitigation).
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import auth_rate_limit, get_current_user
from ..models import User
from ..schemas import (
    AccountDeleteIn,
    LoginIn,
    PasswordChangeIn,
    ProfileUpdateIn,
    RegisterIn,
    TokenOut,
    UserOut,
)
from ..security import (
    create_access_token,
    hash_password,
    issue_refresh_token,
    revoke_all_for_user,
    revoke_refresh_token,
    rotate_refresh_token,
    verify_password,
)
from ..services import audit
from ..services.history_manager import build_history, serialize_alert

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
account = APIRouter(prefix="/api/account", tags=["Account"])

REFRESH_COOKIE = "ir_refresh"
# A real hash of a random password, so unknown e-mails cost the same time as
# known ones (prevents user enumeration by timing).
_DUMMY_HASH = hash_password("timing-equaliser-0")


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, name=u.name, email=u.email, age=u.age, gender=u.gender,
                   role=u.role, contact_number=u.contact_number,
                   created_at=u.created_at.isoformat())


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(REFRESH_COOKIE, token, httponly=True, secure=settings.COOKIE_SECURE,
                        samesite="strict", path="/api/auth",
                        max_age=settings.REFRESH_EXPIRE_DAYS * 86400)


def _session(db: Session, response: Response, user: User, message: str = "") -> TokenOut:
    _set_refresh_cookie(response, issue_refresh_token(db, user.id))
    return TokenOut(access_token=create_access_token(user.id, user.role),
                    expires_in=settings.JWT_EXPIRE_MINUTES * 60,
                    user=user_out(user), message=message)


@router.post("/register", response_model=TokenOut, status_code=201,
             dependencies=[Depends(auth_rate_limit)])
def register(payload: RegisterIn, request: Request, response: Response,
             db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "This email is already registered. Please log in instead.")
    user = User(name=payload.name, email=email, password_hash=hash_password(payload.password),
                age=payload.age, gender=payload.gender, contact_number=payload.contact_number)
    db.add(user)
    db.commit()
    audit.record(db, "register", user.id, request)
    return _session(db, response, user, "Registration successful. Welcome!")


@router.post("/login", response_model=TokenOut, dependencies=[Depends(auth_rate_limit)])
def login(payload: LoginIn, request: Request, response: Response,
          db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active:
        verify_password(payload.password, _DUMMY_HASH)
        audit.record(db, "login_failed", None, request, f"unknown or inactive: {payload.email}")
        raise HTTPException(401, "Incorrect email or password.")

    now = datetime.now(timezone.utc)
    if user.locked_until is not None:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            mins = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            raise HTTPException(423, f"Account temporarily locked after "
                                     f"{settings.MAX_LOGIN_ATTEMPTS} failed attempts. "
                                     f"Try again in about {mins} minute(s).")
        user.locked_until, user.failed_attempts = None, 0

    if not verify_password(payload.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
            user.failed_attempts = 0
            db.commit()
            audit.record(db, "account_locked", user.id, request)
            raise HTTPException(423, f"Too many failed attempts. Account locked for "
                                     f"{settings.LOCKOUT_MINUTES} minutes.")
        db.commit()
        audit.record(db, "login_failed", user.id, request)
        remaining = settings.MAX_LOGIN_ATTEMPTS - user.failed_attempts
        raise HTTPException(401, f"Incorrect email or password. {remaining} attempt(s) "
                                 "left before a temporary lockout.")

    user.failed_attempts, user.locked_until, user.last_login_at = 0, None, now
    db.commit()
    audit.record(db, "login", user.id, request)
    return _session(db, response, user)


@router.post("/refresh", response_model=TokenOut)
def refresh(response: Response, db: Session = Depends(get_db),
            ir_refresh: str | None = Cookie(default=None)):
    if not ir_refresh:
        raise HTTPException(401, "No active session.")
    rotated = rotate_refresh_token(db, ir_refresh)
    if rotated is None:
        response.delete_cookie(REFRESH_COOKIE, path="/api/auth")
        raise HTTPException(401, "Session expired. Please log in again.")
    user_id, new_token = rotated
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, "Account is not available.")
    _set_refresh_cookie(response, new_token)
    return TokenOut(access_token=create_access_token(user.id, user.role),
                    expires_in=settings.JWT_EXPIRE_MINUTES * 60, user=user_out(user))


@router.post("/logout", status_code=204)
def logout(response: Response, db: Session = Depends(get_db),
           ir_refresh: str | None = Cookie(default=None)):
    if ir_refresh:
        revoke_refresh_token(db, ir_refresh)
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")


@router.get("/me", response_model=UserOut)
def me(current: User = Depends(get_current_user)):
    return user_out(current)


# ---------------- account self-service ----------------
@account.patch("", response_model=UserOut)
def update_profile(payload: ProfileUpdateIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    changes = payload.model_dump(exclude_none=True)
    for field, value in changes.items():
        setattr(user, field, " ".join(value.split()) if field == "name" else value)
    db.commit()
    audit.record(db, "profile_update", user.id, request, ",".join(sorted(changes)))
    return user_out(user)


@account.post("/password", status_code=204)
def change_password(payload: PasswordChangeIn, request: Request, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    revoke_all_for_user(db, user.id)  # sign out other devices
    audit.record(db, "password_change", user.id, request)


@account.get("/export")
def export_data(request: Request, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    """Data portability: everything the system stores about the user, as JSON."""
    audit.record(db, "data_export", user.id, request)
    return {"exported_at": datetime.now(timezone.utc).isoformat(),
            "profile": user_out(user).model_dump(),
            "history": build_history(db, user)["records"],
            "alerts": [serialize_alert(a) for a in user.alerts]}


@account.delete("", status_code=204)
def delete_account(payload: AccountDeleteIn, request: Request, response: Response,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(400, "Password is incorrect.")
    uid = user.id
    revoke_all_for_user(db, uid)
    db.delete(user)
    db.commit()
    audit.record(db, "account_deleted", uid, request)
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")
