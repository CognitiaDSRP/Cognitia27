"""Promote an existing user to admin; requires the backend database credentials."""
import argparse
from pathlib import Path
import sys
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import SessionLocal
from app.models.user import User


def main() -> None:
    parser = argparse.ArgumentParser(description="Promote an existing Catalyst user to admin")
    parser.add_argument("email")
    email = parser.parse_args().email.strip().lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            parser.error("No Catalyst user exists with that email; ask them to sign in first")
        user.role = "admin"
        db.commit()
        print(f"Promoted {email} to admin")


if __name__ == "__main__":
    main()
