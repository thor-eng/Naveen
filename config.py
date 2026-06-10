"""
config.py
---------
Loads environment variables from the .env file.
Supabase URL and keys are read here once and reused by the app.
"""

import os
from dotenv import load_dotenv

# Load variables from .env into os.environ
load_dotenv()


class Config:
    """Application settings used by Flask and Supabase."""

    # Flask needs a secret key to sign session cookies (login state)
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")

    # Supabase project URL (example: https://abc123.supabase.co)
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")

    # Supabase anon/public key (safe for browser; we use it from Flask server)
    SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")

    # Password for /admin panel (set in .env — only you should know this)
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

    # Folder where admin-uploaded product images are stored on disk
    UPLOAD_FOLDER = os.path.join("static", "uploads")

    # Allowed image extensions for admin upload
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
