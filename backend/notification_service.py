import json
from datetime import datetime

from .config import APP_TIMEZONE
from .database import AppError, utc_now
from .student_store import StudentStore


def reminder_days(connection):
    row = connection.execute("SELECT value FROM settings WHERE key = 'student_notification_days'").fetchone()
    try:
        values = sorted({int(value) for value in json.loads(row["value"]) if 0 <= int(value) <= 30}, reverse=True) if row else [7, 3, 1, 0]
    except (ValueError, TypeError, json.JSONDecodeError):
        values = [7, 3, 1, 0]
    return values or [0]


def local_date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo:
            parsed = parsed.astimezone(APP_TIMEZONE)
        return parsed.date()
    except ValueError:
        return None


def deadline_info(value, days):
    due_date = local_date(value)
    if not due_date:
        return "blue", "Muddat belgilanmagan"
    today = datetime.now(APP_TIMEZONE).date()
    remaining = (due_date - today).days
    if remaining < 0:
        return "red", f"{abs(remaining)} kun kechikkan"
    if remaining == 0:
        return "red", "Bugun"
    if remaining in days:
        return "orange", f"{remaining} kun qoldi"
    return "blue", f"{remaining} kun qoldi"


def upsert_notification(connection, student, application, notification_type, title, priority, due_at, owner_id, task_id=None, timezone="Asia/Tashkent"):
    application_id = application["id"] if application else None
    dedupe_key = f"{student['id']}:{application_id or 0}:{task_id or 0}:{notification_type}:{due_at or 'none'}"
    timestamp = utc_now()
    connection.execute(
        "INSERT INTO student_notifications(student_id,application_id,task_id,type,title,priority,due_at,timezone,owner_id,dedupe_key,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(dedupe_key) DO UPDATE SET title=excluded.title,priority=excluded.priority,owner_id=excluded.owner_id,updated_at=excluded.updated_at",
        (student["id"], application_id, task_id, notification_type, title, priority, due_at, timezone, owner_id, dedupe_key, timestamp, timestamp),
    )
    return dedupe_key


def sync_student_notifications(connection, student_id):
    student = connection.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student or not student["active"]:
        return
    days = reminder_days(connection)
    applications = connection.execute("SELECT * FROM student_applications WHERE student_id = ? AND active = 1", (student_id,)).fetchall()
    seen = set()

    def add(notification_type, title, priority, due_at="", owner_id=None, application=None, task_id=None, timezone="Asia/Tashkent"):
        seen.add(upsert_notification(connection, student, application, notification_type, title, priority, due_at, owner_id or student["owner_id"], task_id, timezone))

    for application in applications:
        slot = application["university_slot"]
        university = application["university_name"] or "Universitet tanlanmagan"
        prefix = f"{university} · University {slot}"
        owner_id = application["owner_id"] or student["owner_id"]
        if application["interview_status"] == "scheduled" and application["interview_at"]:
            priority, suffix = deadline_info(application["interview_at"], days)
            add("interview", f"{prefix}: suhbat — {student['full_name']} · {suffix}", priority, application["interview_at"], owner_id, application, timezone=application["interview_timezone"] or "Asia/Tashkent")
        if application["registration_status"] != "registration_completed":
            priority, suffix = deadline_info(application["application_deadline"], days)
            notification_type = "registration_deadline" if application["application_deadline"] else "registration_required"
            add(notification_type, f"{prefix}: registratsiya qilinishi kerak · {suffix}", priority, application["application_deadline"], owner_id, application)
        if application["document_send_status"] in ("not_sent", "ready_to_send"):
            add("documents_not_sent", f"{prefix}: hujjatlar jo‘natilmagan", "orange", application["application_deadline"], owner_id, application)
        elif application["document_send_status"] in ("sent", "posted"):
            add("documents_not_delivered", f"{prefix}: hujjatlar universitetga yetib bormagan", "blue", "", owner_id, application)
        if application["admission_status"] == "waiting":
            priority, suffix = deadline_info(application["admission_result_at"], days)
            add("result_check", f"{prefix}: natijani tekshirish kerak · {suffix}", priority, application["admission_result_at"], owner_id, application)
        elif application["admission_status"] == "accepted":
            add("accepted", f"{prefix}: qabul qilindi", "green", application["admission_result_at"], owner_id, application)
        elif application["admission_status"] == "rejected":
            add("rejected", f"{prefix}: rad etildi", "red", application["admission_result_at"], owner_id, application)
    for finance in connection.execute("SELECT * FROM student_finances WHERE student_id = ?", (student_id,)).fetchall():
        application = next((item for item in applications if item["id"] == finance["application_id"]), None)
        university = application["university_name"] if application else "Moliyaviy yozuv"
        if finance["status"] == "invoice_received":
            add("invoice_received", f"{university}: invoice keldi", "green", finance["due_date"], student["owner_id"], application)
        if finance["status"] in ("invoice_received", "payment_pending", "partial") and finance["due_date"]:
            priority, suffix = deadline_info(finance["due_date"], days)
            add("payment_due", f"{university}: to‘lov muddati — {suffix}", priority, finance["due_date"], student["owner_id"], application)
    visa = connection.execute("SELECT * FROM student_visas WHERE student_id = ?", (student_id,)).fetchone()
    if visa and visa["status"] in ("collecting_documents", "reapplication"):
        add("visa_documents_missing", f"{student['full_name']}: viza hujjatlari tayyorlanmagan", "orange", "", visa["owner_id"] or student["owner_id"])
    for task in connection.execute("SELECT * FROM student_tasks WHERE student_id = ? AND status = 'pending'", (student_id,)).fetchall():
        priority, suffix = deadline_info(task["due_at"], days)
        application = next((item for item in applications if item["id"] == task["application_id"]), None)
        add("student_task", f"{task['title']} · {suffix}", priority, task["due_at"], task["owner_id"] or student["owner_id"], application, task["id"])
    if seen:
        placeholders = ",".join("?" for _ in seen)
        connection.execute(f"UPDATE student_notifications SET status = 'completed',completed_at = ?,updated_at = ? WHERE student_id = ? AND status = 'active' AND dedupe_key NOT IN ({placeholders})", [utc_now(), utc_now(), student_id, *seen])
    else:
        connection.execute("UPDATE student_notifications SET status = 'completed',completed_at = ?,updated_at = ? WHERE student_id = ? AND status = 'active'", (utc_now(), utc_now(), student_id))


def complete_notification(database, user, notification_id):
    store = StudentStore(database)
    with database.connect() as connection:
        row = connection.execute("SELECT * FROM student_notifications WHERE id = ?", (notification_id,)).fetchone()
        if not row:
            raise AppError(404, "Bildirishnoma topilmadi")
        store.current(connection, user, row["student_id"])
        timestamp = utc_now()
        connection.execute("UPDATE student_notifications SET status = 'completed',completed_at = ?,updated_at = ? WHERE id = ?", (timestamp, timestamp, notification_id))
        store.activity(connection, row["student_id"], user["id"], "notification_completed", "notification_id", "", notification_id, row["application_id"])
        return {"ok": True}


def notification_settings(database, user, data=None):
    if user["role"] != "admin":
        raise AppError(403, "Eslatma sozlamalarini faqat administrator o‘zgartiradi")
    with database.connect() as connection:
        if data is not None:
            values = data.get("days")
            if not isinstance(values, list) or any(not isinstance(value, int) or value < 0 or value > 30 for value in values):
                raise AppError(422, "Eslatma kunlari 0–30 orasidagi sonlar bo‘lishi kerak")
            connection.execute("INSERT INTO settings(key,value) VALUES ('student_notification_days',?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (json.dumps(sorted(set(values), reverse=True)),))
        return {"days": reminder_days(connection)}
