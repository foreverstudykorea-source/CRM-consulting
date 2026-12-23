import json

from .database import utc_now
from .student_importer import next_uid

UNIVERSITY_STAGES = ("registration_required", "registered", "documents_sent", "documents_delivered", "interview_scheduled", "waiting_result", "accepted", "rejected")


def phone_digits(value):
    return "".join(character for character in str(value or "") if character.isdigit())


def degree_from_service(value):
    text = str(value or "").casefold()
    if "bachelor" in text:
        return "Bachelor"
    if "master" in text:
        return "Master"
    if "phd" in text:
        return "PhD"
    if "language" in text:
        return "Language Course"
    if "kasbiy" in text or "vocational" in text:
        return "Vocational"
    return ""


def sync_student_from_lead(connection, user, lead_id):
    lead = connection.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    if not lead or lead["stage"] != "shartnoma-qildi" or lead["intent"] not in ("consulting", "korea-education", "work-travel"):
        return None
    existing = connection.execute("SELECT id FROM students WHERE lead_id = ?", (lead_id,)).fetchone()
    if existing:
        return existing["id"]
    timestamp = utc_now()
    candidates = []
    for student in connection.execute("SELECT * FROM students WHERE lead_id IS NULL").fetchall():
        if lead["phone_normalized"] and phone_digits(student["phone"]) == lead["phone_normalized"]:
            candidates.append(student)
    if len(candidates) > 1:
        connection.execute(
            "INSERT INTO student_import_rows(sheet_id,sheet_name,source_row,row_hash,raw_json,normalized_name,identity_status,message,created_at) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(sheet_id,sheet_name,source_row) DO UPDATE SET identity_status = 'review',raw_json=excluded.raw_json,message=excluded.message",
            ("crm-leads", "leads", lead_id, f"lead-{lead_id}", json.dumps(dict(lead), ensure_ascii=False, default=str), lead["name"].casefold(), "review", "Bir telefon raqamli bir nechta student topildi", timestamp),
        )
        return None
    if candidates:
        student_id = candidates[0]["id"]
        connection.execute(
            "UPDATE students SET lead_id = ?, contract_date = CASE WHEN contract_date = '' THEN ? ELSE contract_date END, owner_id = COALESCE(owner_id,?), overall_stage = CASE WHEN overall_stage = 'unknown' THEN 'contracted' ELSE overall_stage END, version = version + 1, updated_at = ? WHERE id = ?",
            (lead_id, lead["contracted_at"] or timestamp, lead["owner_id"], timestamp, student_id),
        )
        action = "student_linked_to_lead"
    else:
        student_uid = next_uid(connection, "STU", "student_uid_counter")
        connection.execute(
            "INSERT INTO students(student_uid,lead_id,full_name,phone,contract_date,owner_id,degree,overall_stage,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (student_uid, lead_id, lead["name"], lead["phone"], lead["contracted_at"] or timestamp, lead["owner_id"], degree_from_service(lead["service"]), "contracted", timestamp, timestamp),
        )
        student_id = connection.execute("SELECT id FROM students WHERE student_uid = ?", (student_uid,)).fetchone()["id"]
        action = "student_created_from_lead"
    connection.execute(
        "INSERT INTO student_activities(student_id,actor_id,action,new_value,source,created_at) VALUES (?,?,?,?,?,?)",
        (student_id, user["id"], action, str(lead_id), "lead", timestamp),
    )
    return student_id


def sync_contracted_students(database, user):
    added = 0
    with database.connect() as connection:
        pending = connection.execute(
            "SELECT l.id FROM leads l LEFT JOIN students s ON s.lead_id = l.id WHERE l.stage = 'shartnoma-qildi' AND l.intent IN ('consulting','korea-education','work-travel') AND s.id IS NULL"
        ).fetchall()
        for lead in pending:
            if sync_student_from_lead(connection, user, lead["id"]):
                added += 1
    return added


def ensure_university_applications(connection, actor_id, student_id):
    student = connection.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if student["documents_status"] != "ready":
        return 0
    created = 0
    timestamp = utc_now()
    for slot in (1, 2, 3):
        if connection.execute("SELECT 1 FROM student_applications WHERE student_id = ? AND university_slot = ?", (student_id, slot)).fetchone():
            continue
        application_uid = next_uid(connection, "APP", "student_application_uid_counter")
        connection.execute(
            "INSERT INTO student_applications(application_uid,student_id,university_slot,degree,owner_id,registration_status,pipeline_stage,active,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (application_uid, student_id, slot, student["degree"], student["owner_id"], "registration_required", "registration_required", 1, timestamp, timestamp),
        )
        application_id = connection.execute("SELECT id FROM student_applications WHERE application_uid = ?", (application_uid,)).fetchone()["id"]
        connection.execute(
            "INSERT INTO student_activities(student_id,application_id,actor_id,action,new_value,source,created_at) VALUES (?,?,?,?,?,?,?)",
            (student_id, application_id, actor_id, "application_auto_created", application_uid, "automation", timestamp),
        )
        created += 1
    return created


def sync_documents_state(connection, actor_id, student_id):
    total = connection.execute("SELECT COUNT(*) FROM student_documents WHERE student_id = ? AND required = 1", (student_id,)).fetchone()[0]
    ready = connection.execute("SELECT COUNT(*) FROM student_documents WHERE student_id = ? AND required = 1 AND status IN ('ready','complete','not_required')", (student_id,)).fetchone()[0]
    translation = connection.execute("SELECT * FROM student_translations WHERE student_id = ?", (student_id,)).fetchone()
    status = "unknown"
    if total:
        status = "ready" if total == ready else "collecting"
    if total and total != ready and translation:
        if translation["translation_status"] in ("submitted", "in_progress"):
            status = "translating"
        if translation["apostille_status"] in ("submitted", "in_progress"):
            status = "apostille"
    current = connection.execute("SELECT documents_status,documents_ready_at FROM students WHERE id = ?", (student_id,)).fetchone()
    timestamp = utc_now()
    ready_at = current["documents_ready_at"]
    if status == "ready" and not ready_at:
        ready_at = timestamp
    if current["documents_status"] != status or current["documents_ready_at"] != ready_at:
        connection.execute("UPDATE students SET documents_status = ?,documents_ready_at = ?,version = version + 1,updated_at = ? WHERE id = ?", (status, ready_at, timestamp, student_id))
        connection.execute(
            "INSERT INTO student_activities(student_id,actor_id,action,field_name,old_value,new_value,created_at) VALUES (?,?,?,?,?,?,?)",
            (student_id, actor_id, "documents_status_changed", "documents_status", current["documents_status"], status, timestamp),
        )
    if status == "ready":
        ensure_university_applications(connection, actor_id, student_id)


def derive_pipeline_stage(values):
    if values.get("admission_status") == "accepted":
        return "accepted"
    if values.get("admission_status") == "rejected":
        return "rejected"
    if values.get("admission_status") == "waiting":
        return "waiting_result"
    if values.get("interview_status") == "scheduled":
        return "interview_scheduled"
    if values.get("document_send_status") == "delivered":
        return "documents_delivered"
    if values.get("document_send_status") in ("sent", "posted"):
        return "documents_sent"
    if values.get("registration_status") == "registration_completed":
        return "registered"
    return "registration_required"


def stage_values(stage, current, timestamp):
    if stage not in UNIVERSITY_STAGES:
        raise ValueError("Universitet Kanban statusi noto‘g‘ri")
    values = {"pipeline_stage": stage}
    if stage == "registration_required":
        values["registration_status"] = "registration_required"
    elif stage == "registered":
        values["registration_status"] = "registration_completed"
        if not current.get("registration_submitted_at"):
            values["registration_submitted_at"] = timestamp
    elif stage == "documents_sent":
        values["document_send_status"] = "sent"
        if not current.get("sent_at"):
            values["sent_at"] = timestamp
    elif stage == "documents_delivered":
        values["document_send_status"] = "delivered"
        if not current.get("delivered_at"):
            values["delivered_at"] = timestamp
    elif stage == "interview_scheduled":
        values["interview_status"] = "scheduled"
    elif stage == "waiting_result":
        values["admission_status"] = "waiting"
    elif stage == "accepted":
        values["admission_status"] = "accepted"
    elif stage == "rejected":
        values["admission_status"] = "rejected"
    return values
