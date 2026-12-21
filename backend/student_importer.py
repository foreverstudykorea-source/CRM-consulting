import json
from datetime import datetime, timezone

from .database import AppError, utc_now
from .student_migration import union_find
from .student_schema import MIGRATION_NAME
from .students import SHEET_ID


def cell(row, index):
    return row[index].strip() if index < len(row) else ""


def next_uid(connection, prefix, counter_key):
    year = datetime.now(timezone.utc).year
    connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO NOTHING", (counter_key, "0"))
    connection.execute("UPDATE settings SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT) WHERE key = ?", (counter_key,))
    value = int(connection.execute("SELECT value FROM settings WHERE key = ?", (counter_key,)).fetchone()["value"])
    return f"{prefix}-{year}-{value:06d}"


def document_status(value):
    normalized = value.casefold().strip()
    if not normalized:
        return "unknown"
    if normalized == "false":
        return "missing"
    if normalized == "true":
        return "ready"
    if "tayyor emas" in normalized or "chala" in normalized:
        return "incomplete"
    if "tarjimada" in normalized:
        return "in_progress"
    if "tayyor" in normalized:
        return "ready"
    return "unknown"


def result_status(value):
    normalized = value.casefold().strip()
    if "reg" in normalized and "done" in normalized:
        return "registration_completed", "unknown"
    if "waiting" in normalized:
        return "unknown", "waiting"
    if "fail" in normalized or "reject" in normalized:
        return "unknown", "rejected"
    if "accept" in normalized:
        return "unknown", "accepted"
    if "cancel" in normalized:
        return "unknown", "cancelled"
    return "unknown", "unknown"


def insert_application(connection, student_id, slot, university, degree="", major="", registration_status="unknown", admission_status="unknown", interview_note=""):
    application_uid = next_uid(connection, "APP", "student_application_uid_counter")
    timestamp = utc_now()
    columns = [
        "application_uid", "student_id", "university_slot", "university_name", "degree", "major",
        "registration_status", "admission_status", "interview_note", "created_at", "updated_at",
    ]
    connection.execute(
        f"INSERT INTO student_applications({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
        [application_uid, student_id, slot, university, degree, major, registration_status, admission_status, interview_note, timestamp, timestamp],
    )


def import_documents(connection, student_id, row, timestamp):
    fields = ((4, "Birth Certificate"), (5, "Apostille"), (6, "Foreign Passport"), (7, "ID Passport"), (8, "Father's Passport"), (9, "Mother's Passport"), (10, "Marriage or Death"), (11, "3.5 × 4.5 Photo"), (12, "Certificate"), (13, "Address"))
    for index, document_type in fields:
        raw_value = cell(row, index)
        if not raw_value:
            continue
        connection.execute(
            "INSERT INTO student_documents(student_id,document_type,required,status,updated_at) VALUES (?,?,?,?,?)",
            (student_id, document_type, 1, document_status(raw_value), timestamp),
        )
    apostille = cell(row, 5)
    if apostille:
        connection.execute(
            "INSERT INTO student_translations(student_id,translation_status,apostille_status,updated_at) VALUES (?,?,?,?)",
            (student_id, "unknown", document_status(apostille), timestamp),
        )


def import_applications(connection, student_id, config, row):
    kind = config["kind"]
    if kind == "registration":
        degree = cell(row, 2)
        for slot, university_index, result_index, interview_index in ((1, 5, 7, 6), (2, 8, 9, 6)):
            university = cell(row, university_index)
            if not university:
                continue
            registration_status, admission_status = result_status(cell(row, result_index))
            insert_application(connection, student_id, slot, university, degree, registration_status=registration_status, admission_status=admission_status, interview_note=cell(row, interview_index))
    elif kind == "registration-copy":
        for slot, university_index, result_index in ((1, 3, 4), (2, 5, 6), (3, 7, 8)):
            university = cell(row, university_index)
            if not university:
                continue
            registration_status, admission_status = result_status(cell(row, result_index))
            insert_application(connection, student_id, slot, university, registration_status=registration_status, admission_status=admission_status, interview_note=cell(row, 9))
    elif kind in ("daewon", "kyungwoon"):
        university = "DAEWON" if kind == "daewon" else "KYUNGWOON"
        degree = cell(row, 2) if kind == "kyungwoon" else ""
        major = cell(row, 11 if kind == "daewon" else 12)
        insert_application(connection, student_id, 1, university, degree, major)


def import_ready_students(database, sources):
    records = []
    for source in sources:
        raw_by_hash = {raw["rowHash"]: raw for raw in source["rows"]}
        for record in source["records"]:
            raw = raw_by_hash[record["rowHash"]]
            record["raw"] = {"headers": source["headers"], "row": raw["values"]}
            record["config"] = source["config"]
            records.append(record)
    clusters = union_find(records)
    stats = {"importRows": 0, "studentsCreated": 0, "existingStudentsSkipped": 0, "reviewRows": 0}
    timestamp = utc_now()
    with database.connect() as connection:
        migration = connection.execute("SELECT name FROM schema_migrations WHERE name = ?", (MIGRATION_NAME,)).fetchone()
        if not migration:
            raise AppError(409, "Avval student_pipeline_v1 migratsiyasini bajaring")
        if not database.postgres:
            connection.execute("BEGIN IMMEDIATE")
        for cluster in clusters:
            ready = not cluster["reasons"]
            for record in cluster["records"]:
                config = record["config"]
                raw_json = json.dumps(record["raw"], ensure_ascii=False)
                source_values = (SHEET_ID, config["sheet"], record["rowNumber"])
                connection.execute(
                    "INSERT INTO student_import_rows(sheet_id,sheet_name,source_row,row_hash,raw_json,normalized_name,identity_status,message,created_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(sheet_id,sheet_name,source_row) DO UPDATE SET row_hash=excluded.row_hash,raw_json=excluded.raw_json,normalized_name=excluded.normalized_name",
                    [*source_values, record["rowHash"], raw_json, record["normalizedName"], "pending" if ready else "review", "; ".join(cluster["reasons"]), timestamp],
                )
                stats["importRows"] += 1
                if not ready:
                    stats["reviewRows"] += 1
                    continue
                existing = connection.execute("SELECT student_id FROM student_source_links WHERE sheet_id = ? AND sheet_name = ? AND source_row = ?", source_values).fetchone()
                if existing:
                    student_id = existing["student_id"]
                    stats["existingStudentsSkipped"] += 1
                else:
                    row = record["raw"]["row"]
                    student_uid = next_uid(connection, "STU", "student_uid_counter")
                    degree = cell(row, 2) if config["kind"] in ("registration", "daewon", "kyungwoon") else ""
                    connection.execute(
                        "INSERT INTO students(student_uid,full_name,phone,degree,overall_stage,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                        (student_uid, record["name"], record["phone"], degree, "unknown", timestamp, timestamp),
                    )
                    student_id = connection.execute("SELECT id FROM students WHERE student_uid = ?", (student_uid,)).fetchone()["id"]
                    connection.execute(
                        "INSERT INTO student_source_links(student_id,sheet_id,sheet_name,source_row,row_hash,raw_json,last_seen_at) VALUES (?,?,?,?,?,?,?)",
                        [student_id, *source_values, record["rowHash"], raw_json, timestamp],
                    )
                    if config["kind"] == "documents":
                        import_documents(connection, student_id, row, timestamp)
                    elif config["kind"] in ("registration", "registration-copy", "daewon", "kyungwoon"):
                        import_applications(connection, student_id, config, row)
                    elif config["kind"] == "applications" and record["mappedStatuses"].get("visa_status") == "approved":
                        connection.execute(
                            "INSERT INTO student_visas(student_id,status,note,updated_at) VALUES (?,?,?,?)",
                            (student_id, "approved", cell(row, 14), timestamp),
                        )
                    connection.execute(
                        "INSERT INTO student_activities(student_id,action,new_value,source,created_at) VALUES (?,?,?,?,?)",
                        (student_id, "legacy_import_created", student_uid, "sheets", timestamp),
                    )
                    stats["studentsCreated"] += 1
                connection.execute(
                    "UPDATE student_import_rows SET identity_status = 'imported', proposed_student_id = ?, message = '' WHERE sheet_id = ? AND sheet_name = ? AND source_row = ?",
                    [student_id, *source_values],
                )
    return stats
