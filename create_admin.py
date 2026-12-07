"""CLI setup script to securely create an administrator account in MySQL."""

import argparse
import getpass
import re
import sys
from werkzeug.security import generate_password_hash

from database import (
    DatabaseConnectionError,
    create_user,
    get_user_by_email,
    test_db_connection,
)


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_admin_inputs(full_name, email, password):
    """Validate administrator account inputs before hashing and inserting."""
    errors = []
    if not full_name or len(full_name.strip()) < 2 or len(full_name.strip()) > 100:
        errors.append("Full name must be between 2 and 100 characters.")
    if not email or len(email.strip()) > 150 or not EMAIL_REGEX.match(email.strip()):
        errors.append("Please enter a valid email address (up to 150 characters).")
    if not password or len(password) < 8 or len(password) > 128:
        errors.append("Password must be between 8 and 128 characters.")
    return errors


def prompt_admin_details():
    """Interactively collect administrator details from the terminal."""
    print("=== Smart IT Helpdesk - Create Administrator Account ===")
    full_name = input("Admin Full Name: ").strip()
    email = input("Admin Email Address: ").strip().lower()
    password = getpass.getpass("Admin Password (min 8 characters): ")
    confirm_password = getpass.getpass("Confirm Admin Password: ")

    if password != confirm_password:
        print("[ERROR] Passwords do not match.")
        return None

    return full_name, email, password


def main():
    parser = argparse.ArgumentParser(
        description="Create an administrator account for Smart IT Helpdesk."
    )
    parser.add_argument("--name", help="Administrator full name")
    parser.add_argument("--email", help="Administrator email address")
    parser.add_argument("--password", help="Administrator password (min 8 chars)")
    args = parser.parse_args()

    # Check database readiness before collecting or saving credentials
    ok, status_msg = test_db_connection()
    if not ok:
        print(f"[ERROR] Database check failed: {status_msg}")
        sys.exit(1)

    if args.name and args.email and args.password:
        full_name = args.name.strip()
        email = args.email.strip().lower()
        password = args.password
    elif any([args.name, args.email, args.password]):
        print("[ERROR] Provide all of --name, --email, and --password, or omit all for interactive prompts.")
        sys.exit(1)
    else:
        details = prompt_admin_details()
        if not details:
            sys.exit(1)
        full_name, email, password = details

    errors = validate_admin_inputs(full_name, email, password)
    if errors:
        for err in errors:
            print(f"[ERROR] {err}")
        sys.exit(1)

    try:
        existing_user = get_user_by_email(email)
        if existing_user:
            print(f"[ERROR] An account with email '{email}' already exists (role: {existing_user['role']}).")
            sys.exit(1)

        password_hash = generate_password_hash(password)
        admin_id = create_user(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            role="admin",
        )
        print(f"[OK] Administrator account created successfully (ID: {admin_id}, Email: {email}).")
    except DatabaseConnectionError as err:
        print(f"[ERROR] {err}")
        sys.exit(1)
    except ValueError as err:
        print(f"[ERROR] {err}")
        sys.exit(1)


if __name__ == "__main__":
    main()
