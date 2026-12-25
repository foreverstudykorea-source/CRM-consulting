import os
from datetime import timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
DATABASE_URL = (os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL") or os.getenv("CRM_CONSULTING_DATABASE_URL") or "").strip()
if not DATABASE_URL:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", DATA_DIR / "forever-crm.db"))
APP_ENV = os.getenv("APP_ENV", os.getenv("VERCEL_ENV", "development")).lower()
try:
    APP_TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Tashkent"))
except ZoneInfoNotFoundError:
    APP_TIMEZONE = timezone(timedelta(hours=int(os.getenv("APP_UTC_OFFSET", "5"))))
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true" if APP_ENV == "production" or os.getenv("VERCEL") == "1" else "false").lower() == "true"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", 365 * 24 * 60 * 60))
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@foreverstudy.uz").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
ADMIN_CREDENTIALS_VERSION = os.getenv("ADMIN_CREDENTIALS_VERSION", "").strip()
RESET_USERNAME_PASSWORDS_VERSION = os.getenv("RESET_USERNAME_PASSWORDS_VERSION", "").strip()
MAX_BODY_BYTES = 1_000_000
