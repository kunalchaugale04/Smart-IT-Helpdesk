"""Configuration settings for the Smart IT Helpdesk Management System."""

from datetime import timedelta
import os
import secrets


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEV_SECRET_FILE = os.path.join(BASE_DIR, ".flask_secret")


def load_secret_key():
    """Return a strong Flask secret key without hardcoding a production secret.

    In production, SECRET_KEY must be provided via environment variable.
    In local development, a random key is generated once and persisted locally
    so login sessions remain valid across Flask debug reloads.
    """
    env_secret = os.environ.get("SECRET_KEY", "").strip()
    if env_secret:
        return env_secret

    app_env = os.environ.get(
        "APP_ENV", os.environ.get("FLASK_ENV", "development")
    ).strip().lower()
    if app_env == "production":
        raise RuntimeError(
            "SECRET_KEY environment variable must be set when running in production."
        )

    try:
        if os.path.exists(DEV_SECRET_FILE):
            with open(DEV_SECRET_FILE, "r", encoding="utf-8") as secret_file:
                saved_secret = secret_file.read().strip()
                if len(saved_secret) >= 32:
                    return saved_secret

        generated_secret = secrets.token_hex(32)
        with open(DEV_SECRET_FILE, "w", encoding="utf-8") as secret_file:
            secret_file.write(generated_secret)
        return generated_secret
    except OSError:
        return secrets.token_hex(32)


class Config:
    """Application and XAMPP MySQL database configuration."""

    # Flask security and session settings
    SECRET_KEY = load_secret_key()
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # XAMPP MySQL configuration (override with environment variables if needed)
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "smart_helpdesk")
    DB_CONNECT_TIMEOUT = int(os.environ.get("DB_CONNECT_TIMEOUT", "5"))

    # Domain constants matching database ENUM definitions
    ALLOWED_CATEGORIES = ("Hardware", "Software", "Network", "Printer", "Other")
    ALLOWED_PRIORITIES = ("Low", "Medium", "High")
    ALLOWED_STATUSES = ("Pending", "In Progress", "Resolved")
    ALLOWED_ROLES = ("user", "admin")
