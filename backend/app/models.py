"""
ORM models — SDD §8 ERD and §9 Database Design.

  USER            -> users
  HEALTH_RECORD   -> health_records
  LIFESTYLE_DATA  -> lifestyle_data
  RECOMMENDATION  -> recommendations
  ALERT           -> alerts
  AI_MODEL        -> ai_models
  (supporting)    -> refresh_tokens, audit_logs, system_settings

§9.1 rules: UUID v4 PKs, FK ON DELETE CASCADE, UTC timestamps indexed for
trend queries, enum types for controlled vocabularies, bcrypt-only
passwords, AES-256-GCM encryption for PII (name, contact number).
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base
from .security_types import EncryptedString

RISK_LEVELS = ("Low", "Medium", "High")
DIET_TYPES = ("healthy", "mixed", "junk")
ACTIVITY_LEVELS = ("low", "average", "high")
GENDERS = ("male", "female", "other")
ROLES = ("patient", "admin")
SEVERITIES = ("warning", "critical")

RiskLevelEnum = Enum(*RISK_LEVELS, name="risk_level")
DietTypeEnum = Enum(*DIET_TYPES, name="diet_type")
ActivityEnum = Enum(*ACTIVITY_LEVELS, name="activity_level")
GenderEnum = Enum(*GENDERS, name="gender")
RoleEnum = Enum(*ROLES, name="user_role")
SeverityEnum = Enum(*SEVERITIES, name="alert_severity")


def new_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(EncryptedString)          # PII, encrypted
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(GenderEnum)
    contact_number: Mapped[str] = mapped_column(EncryptedString)  # PII, encrypted
    role: Mapped[str] = mapped_column(RoleEnum, default="patient")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    records: Mapped[list["HealthRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True)


class HealthRecord(Base):
    __tablename__ = "health_records"
    __table_args__ = (Index("ix_record_user_time", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    age: Mapped[int] = mapped_column(Integer)
    weight_kg: Mapped[float] = mapped_column(Float)
    height_cm: Mapped[float] = mapped_column(Float)
    bmi: Mapped[float] = mapped_column(Float)
    glucose: Mapped[float] = mapped_column(Float)              # fasting mg/dL
    family_history: Mapped[bool] = mapped_column(Boolean)
    risk_level: Mapped[str] = mapped_column(RiskLevelEnum)
    risk_score: Mapped[float] = mapped_column(Float)           # 0.0 - 1.0
    probabilities_json: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(String(40), default="rule-fallback")
    used_fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="records")
    lifestyle: Mapped[list["LifestyleData"]] = relationship(
        back_populates="record", cascade="all, delete-orphan", passive_deletes=True)
    recommendations: Mapped[list["Recommendation"]] = relationship(
        back_populates="record", cascade="all, delete-orphan", passive_deletes=True,
        order_by="Recommendation.priority")


class LifestyleData(Base):
    __tablename__ = "lifestyle_data"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("health_records.id", ondelete="CASCADE"), index=True)
    diet_type: Mapped[str] = mapped_column(DietTypeEnum)
    activity_level: Mapped[str] = mapped_column(ActivityEnum)
    sleep_hours: Mapped[float] = mapped_column(Float)
    lifestyle_score: Mapped[float] = mapped_column(Float)      # 0-100, higher = better
    report_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    record: Mapped["HealthRecord"] = relationship(back_populates="lifestyle")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("health_records.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(20))
    priority: Mapped[int] = mapped_column(Integer)             # 1 = most important
    title: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    record: Mapped["HealthRecord"] = relationship(back_populates="recommendations")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alert_user_time", "user_id", "triggered_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    record_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("health_records.id", ondelete="SET NULL"),
        nullable=True, unique=True)  # one alert per record (dedupe)
    severity: Mapped[str] = mapped_column(SeverityEnum)
    previous_level: Mapped[str] = mapped_column(RiskLevelEnum)
    current_level: Mapped[str] = mapped_column(RiskLevelEnum)
    message: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="alerts")


class AIModel(Base):
    __tablename__ = "ai_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(100))
    version: Mapped[str] = mapped_column(String(40), unique=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    accuracy: Mapped[float] = mapped_column(Float)
    macro_f1: Mapped[float] = mapped_column(Float, default=0.0)
    metrics_json: Mapped[str] = mapped_column(Text)
    file_path: Mapped[str] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RefreshToken(Base):
    """Server-side refresh tokens -> rotation + revocation (SDD §11 Session Hijack)."""
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    family_id: Mapped[str] = mapped_column(String(36), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    """Security audit trail (SDD §14.3: audit logs)."""
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_time", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(50), index=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemSetting(Base):
    """Admin-tunable AI / alert parameters (SRS §2.3 Health Administrators)."""
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[float] = mapped_column(Float)
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow,
                                                 onupdate=utcnow)
