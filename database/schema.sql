-- ============================================================================
-- AI-Based Early Insulin Resistance Detection System: PostgreSQL schema
-- Implements SDD §8 (ERD) and §9 (Database Design).
--
-- GENERATED from the Alembic migrations (backend/migrations), which are the
-- source of truth. Do not edit by hand; regenerate with:
--   cd backend && DATABASE_URL=postgresql://x@localhost/x alembic upgrade head --sql > ../database/schema.sql
-- The application applies migrations automatically (python -m app.cli migrate).
--
-- SDD §9.1: UUID v4 PKs · ON DELETE CASCADE · UTC timestamptz indexed for trend
-- queries · native enum types · bcrypt-only passwords · AES-256-GCM ciphertext
-- for PII columns (users.name, users.contact_number).
-- ============================================================================

BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE ai_models (
    id VARCHAR(36) NOT NULL, 
    name VARCHAR(100) NOT NULL, 
    version VARCHAR(40) NOT NULL, 
    algorithm VARCHAR(50) NOT NULL, 
    accuracy FLOAT NOT NULL, 
    macro_f1 FLOAT NOT NULL, 
    metrics_json TEXT NOT NULL, 
    file_path VARCHAR(300) NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    registered_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (version)
);

CREATE TABLE audit_logs (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36), 
    action VARCHAR(50) NOT NULL, 
    detail TEXT NOT NULL, 
    ip_address VARCHAR(64) NOT NULL, 
    user_agent VARCHAR(300) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE INDEX ix_audit_time ON audit_logs (created_at);

CREATE TABLE system_settings (
    key VARCHAR(60) NOT NULL, 
    value FLOAT NOT NULL, 
    description TEXT NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (key)
);

CREATE TYPE gender AS ENUM ('male', 'female', 'other');

CREATE TYPE user_role AS ENUM ('patient', 'admin');

CREATE TABLE users (
    id VARCHAR(36) NOT NULL, 
    name TEXT NOT NULL, 
    email VARCHAR(255) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    age INTEGER NOT NULL, 
    gender gender NOT NULL, 
    contact_number TEXT NOT NULL, 
    role user_role NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    failed_attempts INTEGER NOT NULL, 
    locked_until TIMESTAMP WITH TIME ZONE, 
    last_login_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TYPE risk_level AS ENUM ('Low', 'Medium', 'High');

CREATE TABLE health_records (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    age INTEGER NOT NULL, 
    weight_kg FLOAT NOT NULL, 
    height_cm FLOAT NOT NULL, 
    bmi FLOAT NOT NULL, 
    glucose FLOAT NOT NULL, 
    family_history BOOLEAN NOT NULL, 
    risk_level risk_level NOT NULL, 
    risk_score FLOAT NOT NULL, 
    probabilities_json TEXT NOT NULL, 
    explanation TEXT NOT NULL, 
    model_version VARCHAR(40) NOT NULL, 
    used_fallback BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_health_records_user_id ON health_records (user_id);

CREATE INDEX ix_record_user_time ON health_records (user_id, created_at);

CREATE TABLE refresh_tokens (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    token_hash VARCHAR(64) NOT NULL, 
    family_id VARCHAR(36) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    revoked_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_refresh_tokens_family_id ON refresh_tokens (family_id);

CREATE UNIQUE INDEX ix_refresh_tokens_token_hash ON refresh_tokens (token_hash);

CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id);

CREATE TYPE alert_severity AS ENUM ('warning', 'critical');

CREATE TABLE alerts (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    record_id VARCHAR(36), 
    severity alert_severity NOT NULL, 
    previous_level risk_level NOT NULL, 
    current_level risk_level NOT NULL, 
    message TEXT NOT NULL, 
    suggestion TEXT NOT NULL, 
    is_read BOOLEAN NOT NULL, 
    triggered_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(record_id) REFERENCES health_records (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (record_id)
);

CREATE INDEX ix_alert_user_time ON alerts (user_id, triggered_at);

CREATE INDEX ix_alerts_user_id ON alerts (user_id);

CREATE TYPE diet_type AS ENUM ('healthy', 'mixed', 'junk');

CREATE TYPE activity_level AS ENUM ('low', 'average', 'high');

CREATE TABLE lifestyle_data (
    id VARCHAR(36) NOT NULL, 
    record_id VARCHAR(36) NOT NULL, 
    diet_type diet_type NOT NULL, 
    activity_level activity_level NOT NULL, 
    sleep_hours FLOAT NOT NULL, 
    lifestyle_score FLOAT NOT NULL, 
    report_json TEXT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(record_id) REFERENCES health_records (id) ON DELETE CASCADE
);

CREATE INDEX ix_lifestyle_data_record_id ON lifestyle_data (record_id);

CREATE TABLE recommendations (
    id VARCHAR(36) NOT NULL, 
    record_id VARCHAR(36) NOT NULL, 
    category VARCHAR(20) NOT NULL, 
    priority INTEGER NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    detail TEXT NOT NULL, 
    rationale TEXT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(record_id) REFERENCES health_records (id) ON DELETE CASCADE
);

CREATE INDEX ix_recommendations_record_id ON recommendations (record_id);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;

