"""Application configuration, file storage paths, and runtime settings."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import dotenv_values, set_key

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
PREPARED_DOCS_DIR = DATA_DIR / "prepared_pdfs"
PROFILES_DIR = DATA_DIR / "profiles"
INSPECT_DIR = DATA_DIR / "portal_snapshot"
STATIC_DIR = BASE_DIR / "static"
ENV_FILE = BASE_DIR / ".env"

for _d in (DATA_DIR, UPLOADS_DIR, PREPARED_DOCS_DIR, PROFILES_DIR, INSPECT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Portal URLs (NOTE: never use www.janhit.dgmhup.in because its SSL cert CN is invalid)
PORTAL_BASE_URL = "https://janhit.dgmhup.in/online"
LOGIN_URL = f"{PORTAL_BASE_URL}/"
DASHBOARD_URL = f"{PORTAL_BASE_URL}/Home/Dashboard"
MER_IS_REGISTER_URL = f"{PORTAL_BASE_URL}/MER/isRegister"
MER_INSTRUCTIONS_URL = f"{PORTAL_BASE_URL}/MER/RegistrationInstructions"
MER_FORM_URL = f"{PORTAL_BASE_URL}/MER/MERRegistration_New"
MER_LIST_URL = f"{PORTAL_BASE_URL}/MER/ViewMERList"
MER_APPENDICES_URL = f"{PORTAL_BASE_URL}/MER/UploadAppendices_New"

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
_DEPRECATED_MODEL_MAP = {
    "gemini-2.5-flash": "gemini-3.5-flash-lite",
    "gemini-2.5-pro": "gemini-3.5-flash",
    "gemini-2.5-flash-lite": "gemini-3.5-flash-lite",
    "gemini-2.0-flash": "gemini-3.5-flash-lite",
}
MAX_PORTAL_PDF_BYTES = 5 * 1024 * 1024  # RegistrationInstructions specifies 5 MB per document


def get_settings() -> dict[str, str]:
    """Load current runtime settings from environment and local .env file."""
    file_vals = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
    gemini_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or file_vals.get("GEMINI_API_KEY")
        or ""
    ).strip()
    raw_model = (
        os.environ.get("GEMINI_MODEL")
        or file_vals.get("GEMINI_MODEL")
        or DEFAULT_GEMINI_MODEL
    ).strip()
    gemini_model = _DEPRECATED_MODEL_MAP.get(raw_model, raw_model)
    mobile = (
        os.environ.get("JANHIT_MOBILE")
        or file_vals.get("JANHIT_MOBILE")
        or ""
    ).strip()
    password = (
        os.environ.get("JANHIT_PASSWORD")
        or file_vals.get("JANHIT_PASSWORD")
        or ""
    ).strip()
    return {
        "gemini_api_key": gemini_key,
        "gemini_model": gemini_model,
        "janhit_mobile": mobile,
        "janhit_password": password,
    }


def save_settings(
    gemini_api_key: str | None = None,
    gemini_model: str | None = None,
    janhit_mobile: str | None = None,
    janhit_password: str | None = None,
) -> dict[str, str]:
    """Persist settings to local .env without exposing secrets in logs."""
    if not ENV_FILE.exists():
        ENV_FILE.write_text("", encoding="utf-8")

    updates = {
        "GEMINI_API_KEY": gemini_api_key,
        "GEMINI_MODEL": gemini_model,
        "JANHIT_MOBILE": janhit_mobile,
        "JANHIT_PASSWORD": janhit_password,
    }
    for key, val in updates.items():
        if val is not None:
            cleaned = val.strip()
            set_key(str(ENV_FILE), key, cleaned)
            os.environ[key] = cleaned
    return get_settings()
