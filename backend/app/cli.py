"""
Operations CLI.

    python -m app.cli create-admin --email admin@example.com --name "Admin"
    python -m app.cli migrate
    python -m app.cli sweep-alerts
    python -m app.cli retrain
"""
import argparse
import getpass
import sys

from sqlalchemy import select

from .database import SessionLocal
from .main import bootstrap
from .models import User
from .schemas import RegisterIn
from .security import hash_password


def create_admin(email: str, name: str, password: str | None) -> None:
    password = password or getpass.getpass("Admin password: ")
    RegisterIn(name=name, email=email, password=password, age=30, gender="other",
               contact_number="0000000")  # reuse validation rules
    bootstrap()
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            user = User(name=name, email=email.lower(), password_hash=hash_password(password),
                        age=30, gender="other", contact_number="-", role="admin")
            db.add(user)
            action = "created"
        else:
            user.role, user.is_active = "admin", True
            user.password_hash = hash_password(password)
            action = "promoted"
        db.commit()
        print(f"Admin {action}: {email}")
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("create-admin")
    a.add_argument("--email", required=True)
    a.add_argument("--name", default="Health Administrator")
    a.add_argument("--password", help="omit to be prompted")
    sub.add_parser("migrate")
    sub.add_parser("sweep-alerts")
    sub.add_parser("retrain")
    args = p.parse_args(argv)

    if args.cmd == "create-admin":
        create_admin(args.email, args.name, args.password)
    elif args.cmd == "migrate":
        bootstrap()
        print("Database is up to date.")
    elif args.cmd == "sweep-alerts":
        from .worker import sweep_alerts
        bootstrap()
        print(f"Alerts created: {sweep_alerts()}")
    elif args.cmd == "retrain":
        from .worker import retrain_model_sync
        bootstrap()
        print(retrain_model_sync())
    return 0


if __name__ == "__main__":
    sys.exit(main())
