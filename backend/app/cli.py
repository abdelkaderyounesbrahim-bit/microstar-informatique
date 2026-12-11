from __future__ import annotations

import argparse
import re
from getpass import getpass
from alembic import command
from alembic.config import Config
from pathlib import Path
from sqlalchemy import select
from database.models import AdminUser
from database.session import build_engine, build_session_factory
from backend.app.core.config import settings
from backend.app.core.security import hash_password

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def make_session():
    """Bring the database to the current schema before opening a session.

    Alembic is the single source of truth for schema changes; direct
    ``metadata.create_all`` would create tables without migration history.
    """
    alembic_config = Config(str(PROJECT_ROOT / "database" / "alembic.ini"))
    alembic_config.set_main_option(
        "script_location", str(PROJECT_ROOT / "database" / "migrations")
    )
    command.upgrade(alembic_config, "head")

    engine = build_engine(settings.database_url)
    return build_session_factory(engine)(), engine


def create_admin(username: str | None):
    username = (username or input("Admin username: ")).strip().lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,80}", username):
        raise SystemExit(
            "Username must be 3-80 characters and contain only letters, digits, "
            "dot, underscore or hyphen."
        )
    db, engine = make_session()
    try:
        existing_admin = db.scalar(select(AdminUser.username).order_by(AdminUser.id).limit(1))
        if existing_admin:
            raise SystemExit(
                "MICROSTAR uses a single administrator account. An account already exists; "
                "use the set-password command to maintain it instead of creating another account."
            )
        print("Password input is hidden; typed characters will not appear on screen.")
        password = getpass("Admin password (12+ characters): ")
        confirmation = getpass("Confirm password: ")
        if password != confirmation:
            raise SystemExit("Passwords do not match.")
        # Admin creation is password-only. MFA is an explicit dashboard choice
        # after the owner signs in, scans the QR code, and confirms a TOTP code.
        admin = AdminUser(username=username, password_hash=hash_password(password), is_active=True)
        db.add(admin)
        db.commit()
        print(f"Admin account created: {username}")
    finally:
        db.close()
        engine.dispose()


def set_password(username: str):
    print("Password input is hidden; typed characters will not appear on screen.")
    password = getpass("New admin password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    db, engine = make_session()
    try:
        user = db.scalar(select(AdminUser).where(AdminUser.username == username))
        if not user:
            raise SystemExit("Admin account not found.")
        user.password_hash = hash_password(password)
        user.session_version += 1
        db.commit()
        print(f"Password updated for admin: {username}")
    finally:
        db.close()
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="MICROSTAR management CLI")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin")
    admin.add_argument("--username")
    password = commands.add_parser("set-password")
    password.add_argument("--username", required=True)
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.username)
    elif args.command == "set-password":
        set_password(args.username.strip().lower())


if __name__ == "__main__":
    main()
