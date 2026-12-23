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

WORK_TRAVEL_SOURCE = {
    "key": "work-travel",
    "sheet_id": os.getenv("LEADS_SHEET_ID", "1eKU8ndAUgv1vCibM0vZjN_fJHZj-c7uWeIvAAFMeaxE").strip(),
    "gid": os.getenv("LEADS_SHEET_GID", "0").strip() or "0",
    "intent": "work-travel",
    "status_index": 19,
    "service_index": 7,
}
CONSULTING_SOURCE = {
    "key": "consulting",
    "sheet_id": os.getenv("CONSULTING_LEADS_SHEET_ID", "11Eq_UvkoldoCJxxSh8Q8WAFhCVqs6CC0-r8ZGaQPntM").strip(),
    "gid": os.getenv("CONSULTING_LEADS_SHEET_GID", "0").strip() or "0",
    "intent": "korea-education",
    "status_index": 18,
    "service_index": 9,
    "owner_aliases": {"azada": "Ozoda"},
}
SHEET_SOURCES = (WORK_TRAVEL_SOURCE, CONSULTING_SOURCE)
SHEET_ID = WORK_TRAVEL_SOURCE["sheet_id"]
SHEET_GID = WORK_TRAVEL_SOURCE["gid"]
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
    "kuzga qilishi mumkun": "kuzga", "kerak emas": "kerak-emas", "kerak-emas": "kerak-emas",
    "kerakmas": "kerak-emas", "qilmaydi": "kerak-emas", "sifatsiz": "sifatsiz", "sifatsiz lead": "sifatsiz",
}
SOURCE_MAP = {"ig": "Instagram", "instagram": "Instagram", "tg": "Telegram", "telegram": "Telegram", "fb": "Facebook", "facebook": "Facebook"}


def stage_for(value):
    return STAGE_MAP.get(str(value or "").strip().casefold(), "yangi")


def fetch_lead_rows(source=None):
    source = source or WORK_TRAVEL_SOURCE
    sheet_id = source["sheet_id"]
    gid = source["gid"]
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&gid={quote(gid)}"
    request = Request(url, headers={"User-Agent": "Forever-CRM-Lead-Sync/1.0"})
    with urlopen(request, timeout=30) as response:
        rows = list(csv.reader(io.StringIO(response.read().decode("utf-8-sig"))))
    result = []
    for row_number, row in enumerate(rows[1:], start=2):
        row = row + [""] * (26 - len(row))
        external_id = row[0].strip()
        name = row[13].strip()
        phone = row[14].strip()
        owner_name = row[16].strip()
        note_parts = []
        shifted_contact = source["key"] == "consulting" and not 9 <= len("".join(character for character in phone if character.isdigit())) <= 15 and 9 <= len("".join(character for character in row[13] if character.isdigit())) <= 15
        if shifted_contact:
            name = row[12].strip()
            phone = row[13].strip()
            owner_name = row[15].strip() or owner_name
            if row[14].strip():
                note_parts.append(row[14].strip())
        if not name and not phone:
            continue
        source_key = row[11].strip().lower()
        if source["key"] == "consulting":
            certificate = row[11].strip() if shifted_contact else row[12].strip()
            if certificate:
                note_parts.append(f"Sertifikat javobi: {certificate}")
        if row[17].strip():
            note_parts.append(row[17].strip())
        note_parts.append("Google Sheets import")
        aliases = source.get("owner_aliases", {})
        owner_name = aliases.get(owner_name.casefold(), owner_name)
        service_index = source["service_index"]
        result.append({
            "external_id": external_id or f"{sheet_id}:{gid}:{row_number}",
            "row_id": str(row_number),
            "name": name or "Noma’lum lead",
            "phone": phone,
            "source": SOURCE_MAP.get(source_key, "Sayt"),
            "service": row[service_index].strip() or row[9].strip() or "Konsultatsiya",
            "form_name": row[9].strip(),
            "campaign_name": row[7].strip(),
            "note": "\n".join(note_parts),
            "owner_name": owner_name,
            "stage": stage_for(row[source["status_index"]]),
            "created_time": row[1].strip(),
            "ad_id": row[2].strip(), "ad_name": row[3].strip(), "adset_id": row[4].strip(), "adset_name": row[5].strip(),
            "campaign_id": row[6].strip(), "form_id": row[8].strip(), "platform": source_key,
            "is_organic": row[10].strip(),
            "intent": source.get("intent") or classify_intent({"service": row[service_index].strip(), "form_name": row[9].strip(), "note": row[17].strip()}),
        })
    return result


def setting_key(source, suffix):
    prefix = "lead_sheet" if source["key"] == "work-travel" else f"{source['key']}_lead_sheet"
    return f"{prefix}_{suffix}"


def set_setting(database, key, value):
    with database.connect() as connection:
        connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def sync_lead_sheet(database, force=False, source=None):
    source = source or WORK_TRAVEL_SOURCE
    with _lock:
        status = sync_status(database, source)
        if not force and status.get("lastSync"):
            last = datetime.fromisoformat(status["lastSync"].replace("Z", "+00:00"))
            age = (datetime.now(timezone.utc) - last).total_seconds()
            if age < COOLDOWN_SECONDS:
                return {**status, "skippedCooldown": True}
        try:
            rows = fetch_lead_rows(source)
            admin = database.primary_admin()
            result = database.import_sheet_rows(rows, admin, check_phone=False)
            students_added = sync_contracted_students(database, admin)
        except Exception as error:
            set_setting(database, setting_key(source, "last_error"), str(error)[:500])
            raise AppError(502, f"Google Sheets’dan leadlarni yuklashda xato ({source['key']}): {type(error).__name__}") from error
        timestamp = utc_now()
        payload = {
            "ok": not result["errors"],
            "imported": len(result["imported"]),
            "duplicates": len(result["duplicates"]),
            "errors": len(result["errors"]),
            "errorDetails": result["errors"][:5],
            "lastSync": timestamp,
            "studentsAdded": students_added,
            "sourceSheetId": source["sheet_id"],
            "sourceKey": source["key"],
        }
        set_setting(database, setting_key(source, "last_sync"), timestamp)
        set_setting(database, setting_key(source, "last_result"), json.dumps(payload, ensure_ascii=False))
        if result["errors"]:
            set_setting(database, setting_key(source, "last_error"), json.dumps(result["errors"][:5], ensure_ascii=False))
        else:
            set_setting(database, setting_key(source, "last_error"), "")
        return payload


def sync_status(database, source=None):
    source = source or WORK_TRAVEL_SOURCE
    keys = tuple(setting_key(source, suffix) for suffix in ("last_sync", "last_result", "last_error"))
    with database.connect() as connection:
        placeholders = ",".join("?" for _ in keys)
        rows = connection.execute(f"SELECT key,value FROM settings WHERE key IN ({placeholders})", keys).fetchall()
        values = {row["key"]: row["value"] for row in rows}
    result = {
        "lastSync": values.get(setting_key(source, "last_sync"), ""),
        "lastError": values.get(setting_key(source, "last_error"), ""),
        "sourceSheetId": source["sheet_id"],
        "sourceKey": source["key"],
    }
    if values.get(setting_key(source, "last_result")):
        try:
            result.update(json.loads(values[setting_key(source, "last_result")]))
        except json.JSONDecodeError:
            pass
    return result


def sync_all_lead_sheets(database, force=False):
    sources = {}
    for source in SHEET_SOURCES:
        try:
            sources[source["key"]] = sync_lead_sheet(database, force=force, source=source)
        except AppError as error:
            sources[source["key"]] = {
                "ok": False, "imported": 0, "duplicates": 0, "errors": 1,
                "errorDetails": [{"source": source["key"], "message": error.message}],
                "lastSync": sync_status(database, source).get("lastSync", ""), "studentsAdded": 0,
            }
    error_details = []
    for key, result in sources.items():
        for detail in result.get("errorDetails", []):
            error_details.append({**detail, "source": detail.get("source", key)})
    timestamp = utc_now()
    payload = {
        "ok": all(result.get("ok") for result in sources.values()),
        "imported": sum(result.get("imported", 0) for result in sources.values()),
        "duplicates": sum(result.get("duplicates", 0) for result in sources.values()),
        "errors": sum(result.get("errors", 0) for result in sources.values()),
        "errorDetails": error_details[:10],
        "lastSync": max((result.get("lastSync", "") for result in sources.values()), default=timestamp),
        "studentsAdded": sum(result.get("studentsAdded", 0) for result in sources.values()),
        "sourceSheetId": SHEET_ID,
        "sourceSheetIds": [source["sheet_id"] for source in SHEET_SOURCES],
        "sources": sources,
    }
    set_setting(database, "lead_sheet_all_last_sync", timestamp)
    set_setting(database, "lead_sheet_all_last_result", json.dumps(payload, ensure_ascii=False))
    set_setting(database, "lead_sheet_all_last_error", json.dumps(error_details[:10], ensure_ascii=False) if error_details else "")
    return payload


def all_sync_status(database):
    with database.connect() as connection:
        rows = connection.execute("SELECT key,value FROM settings WHERE key IN ('lead_sheet_all_last_sync','lead_sheet_all_last_result','lead_sheet_all_last_error')").fetchall()
        values = {row["key"]: row["value"] for row in rows}
    if values.get("lead_sheet_all_last_result"):
        try:
            result = json.loads(values["lead_sheet_all_last_result"])
        except json.JSONDecodeError:
            result = {}
    else:
        result = sync_status(database)
    result["lastError"] = values.get("lead_sheet_all_last_error", result.get("lastError", ""))
    result["sourceSheetIds"] = [source["sheet_id"] for source in SHEET_SOURCES]
    result["sources"] = {source["key"]: sync_status(database, source) for source in SHEET_SOURCES}
    return result
