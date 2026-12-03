import os

from dotenv import load_dotenv
from sqlalchemy import select

from src.db.session import SessionLocal
from src.models.user import User, UserRole
from src.security.password import hash_password


load_dotenv()

ADMIN_EMAIL = os.environ["ADMIN_EMAIL"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]


def main():
    db = SessionLocal()

    try:
        existing = db.scalar(
            select(User).where(User.email == ADMIN_EMAIL)
        )

        if existing:
            existing.password_hash = hash_password(ADMIN_PASSWORD)
            existing.role = UserRole.ADMIN
            existing.is_active = True
            db.commit()

            print("Admin password updated successfully.")
            print(f"Email: {ADMIN_EMAIL}")
            return

        admin = User(
            email=ADMIN_EMAIL,
            password_hash=hash_password(ADMIN_PASSWORD),
            role=UserRole.ADMIN,
            is_active=True,
        )

        db.add(admin)
        db.commit()

        print("Admin created successfully.")
        print(f"Email: {ADMIN_EMAIL}")

    finally:
        db.close()


if __name__ == "__main__":
    main()