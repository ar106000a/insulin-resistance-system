"""
Security service (SDD §11): bcrypt hashing, short-lived JWT access tokens,
rotating refresh tokens with reuse detection.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import settings
from .models import RefreshToken, new_uuid
from .security_types import decrypt_text, encrypt_text  # noqa: F401 (re-export)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto",
                           bcrypt__rounds=settings.BCRYPT_ROUNDS)


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except Exception:
        return False


# ---------------- access tokens ----------------
def create_access_token(user_id: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": user_id, "role": role, "type": "access", "iat": now,
               "exp": now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),
               "jti": new_uuid()}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None
    return payload if payload.get("type") == "access" else None


# ---------------- refresh tokens (rotation) ----------------
def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_refresh_token(db: Session, user_id: str, family_id: str | None = None) -> str:
    token = secrets.token_urlsafe(48)
    db.add(RefreshToken(
        user_id=user_id, token_hash=_hash_token(token), family_id=family_id or new_uuid(),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_EXPIRE_DAYS)))
    db.commit()
    return token


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def rotate_refresh_token(db: Session, token: str) -> tuple[str, str] | None:
    """Return (user_id, new_token) or None. Reuse of a revoked token revokes the family."""
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _hash_token(token)))
    if row is None:
        return None
    now = datetime.now(timezone.utc)
    if row.revoked_at is not None:
        revoke_family(db, row.family_id)  # token theft suspected
        return None
    if _aware(row.expires_at) <= now:
        return None
    row.revoked_at = now
    db.commit()
    return row.user_id, issue_refresh_token(db, row.user_id, row.family_id)


def revoke_family(db: Session, family_id: str) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id,
                                          RefreshToken.revoked_at.is_(None))
               .values(revoked_at=datetime.now(timezone.utc)))
    db.commit()


def revoke_refresh_token(db: Session, token: str) -> None:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _hash_token(token)))
    if row is not None:
        revoke_family(db, row.family_id)


def revoke_all_for_user(db: Session, user_id: str) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id,
                                          RefreshToken.revoked_at.is_(None))
               .values(revoked_at=datetime.now(timezone.utc)))
    db.commit()
