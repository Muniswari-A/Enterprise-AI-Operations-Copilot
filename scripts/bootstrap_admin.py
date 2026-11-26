import argparse
import os
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_path = Path(__file__).resolve().parent.parent / "backend"
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

from app.database.session import SessionLocal
from app.core.bootstrap import bootstrap_admin_user


def main():
    parser = argparse.ArgumentParser(description="Bootstrap initial Super Admin user")
    parser.add_argument("--email", type=str, help="Admin email address", default=os.getenv("BOOTSTRAP_ADMIN_EMAIL"))
    parser.add_argument("--password", type=str, help="Admin password", default=os.getenv("BOOTSTRAP_ADMIN_PASSWORD"))

    args = parser.parse_args()

    email = args.email
    password = args.password

    if not email or not password:
        print("ERROR: Admin email and password must be supplied via --email/--password or environment variables BOOTSTRAP_ADMIN_EMAIL/BOOTSTRAP_ADMIN_PASSWORD")
        sys.exit(1)

    db = SessionLocal()
    try:
        admin_user = bootstrap_admin_user(db, email=email, password=password)
        print(f"SUCCESS: Super Admin bootstrapped successfully. ID={admin_user.id}, Email={admin_user.email}")
    except Exception as e:
        print(f"ERROR: Failed to bootstrap admin: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
