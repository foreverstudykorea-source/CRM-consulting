import csv
import io
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen

SHEET_ID = os.getenv("STUDENTS_SHEET_ID", "1crjXu8i_86g9avezChLz9oi-y-kYSoHipjvJhw2V0UQ").strip()
SOURCE_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?usp=sharing"
CACHE_TTL_SECONDS = 120
SHEETS = (
    {"key": "registration", "label": "Universitet", "sheet": "University Registration", "name": 1, "kind": "registration", "fields": (2, 5, 6, 7)},
    {"key": "applications", "label": "Arizalar", "sheet": "Form responses 1", "name": 1, "kind": "applications", "fields": (4, 5, 13, 14)},
    {"key": "documents", "label": "Hujjatlar", "sheet": "Documents", "name": 2, "kind": "documents", "fields": (1, 3, 12, 13)},
    {"key": "daewon", "label": "DAEWON", "sheet": "DAEWON", "name": 2, "kind": "daewon", "fields": (8, 10, 11, 6)},
    {"key": "kyungwoon", "label": "KYUNGWOON", "sheet": "KYUNGWOON", "name": 3, "kind": "kyungwoon", "fields": (2, 9, 11, 12, 7)},
    {"key": "registration-copy", "label": "Universitet nusxasi", "sheet": "Copy of University Registration", "name": 1, "kind": "registration-copy", "fields": (3, 4, 5, 6, 9)},
    {"key": "registration-backup", "label": "Arizalar zaxirasi", "sheet": "Registration format_Backup", "name": 1, "kind": "applications", "fields": (4, 5, 13, 14)},
)
_cache = {"expires": 0, "data": None}
_cache_lock = threading.Lock()


def cell(row, index):
    return row[index].strip() if index < len(row) else ""


def registration_group(row, indexes):
    results = [cell(row, index) for index in indexes]
    universities = [cell(row, index) for index in ((5, 8) if 7 in indexes else (3, 5, 7))]
    normalized = [value.lower() for value in results if value]
    if any("waiting" in value or "kutil" in value for value in normalized):
        return "Natija kutilmoqda"
    if any("reg" in value and "done" in value or "accept" in value or "passed" in value for value in normalized):
        return "Ro‘yxatdan o‘tdi"
    if normalized and all("fail" in value or "reject" in value for value in normalized):
        return "Rad etildi"
    if normalized:
        return "Natija kiritilgan"
    if any(universities):
        return "Ariza topshirildi"
    return "Ro‘yxat"


def group_for(config, row):
    kind = config["kind"]
    if kind == "registration":
        return registration_group(row, (7, 9))
    if kind == "registration-copy":
        return registration_group(row, (4, 6, 8))
    if kind == "documents":
        status = cell(row, 3)
        if not status:
            return "Hujjatlar kiritilmagan"
        normalized = status.lower()
        if "chala" in normalized or "tayyor emas" in normalized:
            return "Chala hujjatlar"
        if "tayyor" in normalized:
            return "Tayyor hujjatlar"
        return status
    if kind in ("daewon", "kyungwoon"):
        major_index = 11 if kind == "daewon" else 12
        return cell(row, major_index) or "Mutaxassislik ko‘rsatilmagan"
    note = cell(row, 14)
    if "viza" in note.lower():
        return "Viza olganlar"
    if note:
        return "Izohlangan arizalar"
    return "Yangi arizalar"


def status_for(config, row, group):
    kind = config["kind"]
    if kind == "registration":
        return cell(row, 7) or cell(row, 9) or group
    if kind == "registration-copy":
        return cell(row, 4) or cell(row, 6) or cell(row, 8) or group
    if kind == "documents":
        return cell(row, 3) or group
    if kind in ("daewon", "kyungwoon"):
        return cell(row, 11 if kind == "daewon" else 12) or group
    return cell(row, 14) or group


def load_section(config):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={quote(config['sheet'])}"
    request = Request(url, headers={"User-Agent": "Forever-CRM/1.0"})
    with urlopen(request, timeout=25) as response:
        rows = list(csv.reader(io.StringIO(response.read().decode("utf-8-sig"))))
    headers = rows[0] if rows else []
    items = []
    for row_number, row in enumerate(rows[1:], start=2):
        name = cell(row, config["name"])
        if not name:
            continue
        details = []
        for index, value in enumerate(row):
            value = value.strip()
            if not value:
                continue
            label = headers[index].strip() if index < len(headers) and headers[index].strip() else f"Ustun {index + 1}"
            details.append({"label": label, "value": value})
        fields = []
        for index in config["fields"]:
            value = cell(row, index)
            if value:
                label = headers[index].strip() if index < len(headers) and headers[index].strip() else f"Ustun {index + 1}"
                fields.append({"label": label, "value": value})
        group = group_for(config, row)
        items.append({
            "id": f"{config['key']}-{row_number}",
            "name": name,
            "group": group,
            "status": status_for(config, row, group),
            "fields": fields,
            "details": details,
        })
    return {**config, "items": items, "error": None}


def get_students(force=False):
    now = time.time()
    with _cache_lock:
        if not force and _cache["data"] and _cache["expires"] > now:
            return _cache["data"]
    sections = []
    with ThreadPoolExecutor(max_workers=len(SHEETS)) as executor:
        futures = {executor.submit(load_section, config): config for config in SHEETS}
        for future, config in futures.items():
            try:
                sections.append(future.result())
            except Exception as error:
                sections.append({**config, "items": [], "error": str(error)})
    data = {
        "sourceUrl": SOURCE_URL,
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sections": sections,
    }
    with _cache_lock:
        _cache["data"] = data
        _cache["expires"] = time.time() + CACHE_TTL_SECONDS
    return data
