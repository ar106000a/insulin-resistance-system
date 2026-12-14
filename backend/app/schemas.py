"""
Request/response validation (SRS §3.2 Inputs & Error Handling).
Out-of-range or missing values are rejected with clear messages before they
reach the AI model or the database.
"""
import re

from pydantic import BaseModel, EmailStr, Field, field_validator

PHONE_RE = re.compile(r"\+?[0-9][0-9\-\s]{6,19}")


def _strong_password(v: str) -> str:
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must contain at least one letter and one number.")
    return v


# ---------------- Auth (FR-PR-06, FR-PL-07) ----------------
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    age: int = Field(ge=10, le=120)
    gender: str = Field(pattern="^(male|female|other)$")
    contact_number: str = Field(min_length=7, max_length=20)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return _strong_password(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return v

    @field_validator("contact_number")
    @classmethod
    def contact_format(cls, v: str) -> str:
        if not PHONE_RE.fullmatch(v.strip()):
            raise ValueError("Contact number may contain digits, spaces, '-' and an optional leading '+'.")
        return v.strip()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    age: int
    gender: str
    role: str
    contact_number: str
    created_at: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
    message: str = ""


class ProfileUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    age: int | None = Field(default=None, ge=10, le=120)
    gender: str | None = Field(default=None, pattern="^(male|female|other)$")
    contact_number: str | None = Field(default=None, min_length=7, max_length=20)

    @field_validator("contact_number")
    @classmethod
    def contact_format(cls, v: str | None) -> str | None:
        if v is not None and not PHONE_RE.fullmatch(v.strip()):
            raise ValueError("Contact number may contain digits, spaces, '-' and an optional leading '+'.")
        return v.strip() if v else v


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return _strong_password(v)


class AccountDeleteIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


# ---------------- Risk prediction (FR-RP-01) ----------------
class PredictIn(BaseModel):
    age: int = Field(ge=10, le=120, description="Age in years")
    weight_kg: float = Field(ge=20, le=300, description="Weight in kilograms")
    height_cm: float = Field(ge=80, le=250, description="Height in centimetres")
    glucose: float = Field(ge=40, le=500, description="Fasting blood glucose in mg/dL")
    family_history: bool = Field(description="Diabetes in parents or siblings")


# ---------------- Lifestyle (FR-LA-02) ----------------
class LifestyleIn(BaseModel):
    record_id: str | None = None   # defaults to the latest assessment
    diet_type: str = Field(default="mixed", pattern="^(healthy|mixed|junk)$")
    activity_level: str = Field(default="average", pattern="^(low|average|high)$")
    sleep_hours: float = Field(default=7.0, ge=0, le=16)


# ---------------- Admin ----------------
class SettingUpdateIn(BaseModel):
    value: float


class UserAdminUpdateIn(BaseModel):
    is_active: bool | None = None
    role: str | None = Field(default=None, pattern="^(patient|admin)$")
