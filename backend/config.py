import os
from datetime import timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", DATA_DIR / "forever-crm.db"))
APP_ENV = os.getenv("APP_ENV", "development").lower()
DEMO_MODE = APP_ENV != "production"
try:
    APP_TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Tashkent"))
except ZoneInfoNotFoundError:
    APP_TIMEZONE = timezone(timedelta(hours=int(os.getenv("APP_UTC_OFFSET", "5"))))
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true" if APP_ENV == "production" else "false").lower() == "true"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", 7 * 24 * 60 * 60))
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@foreverstudy.uz").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
DEMO_PASSWORD = "Demo123!"
MAX_BODY_BYTES = 1_000_000
