import csv
import io
import json
import os
import threading
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen

from .database import AppError, classify_intent, utc_now
from .student_automation import sync_contracted_students

SHEET_ID = os.getenv("LEADS_SHEET_ID", "1eKU8ndAUgv1vCibM0vZjN_fJHZj-c7uWeIvAAFMeaxE").strip()
SHEET_GID = os.getenv("LEADS_SHEET_GID", "0").strip() or "0"
COOLDOWN_SECONDS = 60
_lock = threading.Lock()

STAGE_MAP = {
    "created": "yangi", "new": "yangi", "yangi": "yangi", "yangi leadlar": "yangi",
    "kotarmadi": "kotarmadi", "ko‘tarmadi": "kotarmadi", "ko'tarmadi": "kotarmadi",
    "band": "band", "band ekan": "band", "qiziqdi": "qiziqdi",
    "oylab-koradi": "oylab-koradi", "o‘ylab ko‘radi": "oylab-koradi", "oylab ko'radi": "oylab-koradi",
    "meeting": "meeting", "meeting belgilandi": "meeting", "qayta-aloqa": "qayta-aloqa",
    "qayta aloqa": "qayta-aloqa", "qayta tel": "qayta-aloqa", "shartnoma": "shartnoma",
    "shartnoma qilmoqchi": "shartnoma", "shartnoma qildi": "shartnoma-qildi",
    "shartnoma-qildi": "shartnoma-qildi", "kuzga": "kuzga", "kuzga qilishi mumkin": "kuzga",
    "kerak emas": "kerak-emas", "kerak-emas": "kerak-emas", "qilmaydi": "kerak-emas",
    "sifatsiz": "sifatsiz", "sifatsiz lead": "sifatsiz",
}
SOURCE_MAP = {"ig": "Instagram", "instagram": "Instagram", "tg": "Telegram", "telegram": "Telegram", "fb": "Facebook", "facebook": "Facebook"}


def stage_for(value):
    return STAGE_MAP.get(str(value or "").strip().casefold(), "yangi")


def fetch_lead_rows():
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&gid={quote(SHEET_GID)}"
    request = Request(url, headers={"User-Agent": "Forever-CRM-Lead-Sync/1.0"})
    with urlopen(request, timeout=30) as response:
        rows = list(csv.reader(io.StringIO(response.read().decode("utf-8-sig"))))
    result = []
    for row_number, row in enumerate(rows[1:], start=2):
        row = row + [""] * (21 - len(row))
        external_id = row[0].strip()
        name = row[13].strip()
        phone = row[14].strip()
        if not name and not phone:
            continue
        source_key = row[11].strip().lower()
        note_text = row[17].strip()
        result.append({
            "external_id": external_id or f"{SHEET_ID}:{SHEET_GID}:{row_number}",
            "row_id": str(row_number),
            "name": name or "Noma’lum lead",
            "phone": phone,
            "source": SOURCE_MAP.get(source_key, "Sayt"),
            "service": row[7].strip() or row[9].strip() or "Konsultatsiya",
            "form_name": row[9].strip(),
            "campaign_name": row[7].strip(),
            "note": f"{note_text}\nGoogle Sheets import" if note_text else "Google Sheets import",
            "owner_name": row[16].strip(),
            "stage": stage_for(row[19]),
            "created_time": row[1].strip(),
            "ad_id": row[2].strip(), "ad_name": row[3].strip(), "adset_id": row[4].strip(), "adset_name": row[5].strip(),
            "campaign_id": row[6].strip(), "form_id": row[8].strip(), "platform": source_key,
            "is_organic": row[10].strip(), "intent": classify_intent({"service": row[7].strip(), "form_name": row[9].strip(), "note": note_text}),
        })
    return result


def set_setting(database, key, value):
    with database.connect() as connection:
        connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def sync_lead_sheet(database, force=False):
    with _lock:
        status = sync_status(database)
        if not force and status.get("lastSync"):
            last = datetime.fromisoformat(status["lastSync"].replace("Z", "+00:00"))
            age = (datetime.now(timezone.utc) - last).total_seconds()
            if age < COOLDOWN_SECONDS:
                return {**status, "skippedCooldown": True}
        try:
            rows = fetch_lead_rows()
            admin = database.primary_admin()
            result = database.import_sheet_rows(rows, admin, check_phone=False)
            students_added = sync_contracted_students(database, admin)
        except Exception as error:
            set_setting(database, "lead_sheet_last_error", str(error)[:500])
            raise AppError(502, f"Google Sheets’dan leadlarni yuklashda xato: {type(error).__name__}") from error
        timestamp = utc_now()
        payload = {
            "ok": not result["errors"],
            "imported": len(result["imported"]),
            "duplicates": len(result["duplicates"]),
            "errors": len(result["errors"]),
            "errorDetails": result["errors"][:5],
            "lastSync": timestamp,
            "studentsAdded": students_added,
            "sourceSheetId": SHEET_ID,
        }
        set_setting(database, "lead_sheet_last_sync", timestamp)
        set_setting(database, "lead_sheet_last_result", json.dumps(payload, ensure_ascii=False))
        if result["errors"]:
            set_setting(database, "lead_sheet_last_error", json.dumps(result["errors"][:5], ensure_ascii=False))
        else:
            set_setting(database, "lead_sheet_last_error", "")
        return payload


def sync_status(database):
    with database.connect() as connection:
        rows = connection.execute("SELECT key,value FROM settings WHERE key IN ('lead_sheet_last_sync','lead_sheet_last_result','lead_sheet_last_error')").fetchall()
        values = {row["key"]: row["value"] for row in rows}
    result = {"lastSync": values.get("lead_sheet_last_sync", ""), "lastError": values.get("lead_sheet_last_error", ""), "sourceSheetId": SHEET_ID}
    if values.get("lead_sheet_last_result"):
        try:
            result.update(json.loads(values["lead_sheet_last_result"]))
        except json.JSONDecodeError:
            pass
    return result
