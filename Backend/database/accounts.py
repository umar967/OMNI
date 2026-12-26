"""Provision local accounts outside the public sign-up flow."""
from getpass import getpass

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from Backend.app.auth import account, create
from Backend.database import engine


def password(label):
    value = getpass(f"{label} password (12+ characters): ")
    if value != getpass("Confirm password: "):
        raise SystemExit("Passwords did not match. No changes made.")
    return value


def main():
    with engine().connect() as conn:
        if account(conn, "admin"):
            print("Admin already exists. Sign in with your existing password.")
            return
    admin_password = password("Admin")
    email = input("Email for the engineer who owns the existing workspace: ").strip()
    owner_password = password("Engineer")
    try:
        with engine().begin() as conn:
            create(conn, "Admin", admin_password, "admin", None)
            existing = account(conn, email.lower())
            if existing:
                raise SystemExit("Email already registered. Use a new email for the existing workspace. No changes made.")
            create(conn, email, owner_password, "engineer", "legacy")
    except HTTPException as exc:
        raise SystemExit(exc.detail) from None
    except IntegrityError:
        raise SystemExit("Accounts already provisioned. No changes made.") from None
    print("Accounts created. Sign in with Admin or your engineer email.")


if __name__ == "__main__":
    main()
