import json
import re
from datetime import datetime
from decimal import Decimal

from .config import APP_TIMEZONE
from .database import AppError, utc_now
from .student_importer import next_uid

STUDENT_STAGES = ("contracted", "documents_collecting", "translation_apostille", "university_applications", "accepted", "tuition_fee", "visa_process", "visa_approved", "departed", "unknown")
STUDENT_FIELDS = {"full_name", "phone", "contract_number", "contract_date", "degree", "intake_season", "intake_year", "note", "active", "documents_status", "documents_ready_at", "branch_id"}
APPLICATION_FIELDS = {
    "university_slot", "university_name", "degree", "major", "application_deadline", "owner_id",
    "registration_status", "registration_submitted_at", "application_number", "document_send_status",
    "sent_at", "tracking_number", "delivered_at", "interview_status", "interview_at", "interview_link",
    "interview_note", "admission_status", "admission_result_at", "admission_letter_file_id",
    "scholarship_amount", "scholarship_currency", "active", "pipeline_stage", "faculty", "track",
    "registration_start_at", "application_fee", "contract_amount", "payment_due_at", "interview_timezone", "note",
}
SECTION_FIELDS = {
    "documents": ({"document_type", "required", "status", "missing_reason", "deadline", "file_id", "note"}, "student_documents"),
    "translation": ({"translation_status", "apostille_status", "submitted_at", "ready_at", "owner_id", "note"}, "student_translations"),
    "finances": ({"application_id", "finance_type", "status", "amount", "currency", "scholarship_amount", "amount_paid", "remaining_amount", "due_date", "paid_at", "invoice_file_id", "receipt_file_id"}, "student_finances"),
    "visa": ({"status", "visa_type", "submitted_at", "expected_result_at", "result_at", "rejection_reason", "visa_file_id", "owner_id", "note"}, "student_visas"),
    "departure": ({"ticket_status", "accommodation_status", "departure_at", "arrived_at", "note"}, "student_departures"),
}
APPLICATION_FILTERS = {
    "registrationStatus": "registration_status",
    "documentSendStatus": "document_send_status",
    "interviewStatus": "interview_status",
    "admissionStatus": "admission_status",
    "pipelineStage": "pipeline_stage",
}


def snake_key(value):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", value).lower()


def camel_key(value):
    return re.sub(r"_([a-z])", lambda match: match.group(1).upper(), value)


def camelize(value):
    if isinstance(value, dict):
        return {camel_key(key): camelize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [camelize(item) for item in value]
    if isinstance(value, Decimal):
        return float(value)
    return value


def cleaned(data, allowed):
    result = {}
    for key, value in (data or {}).items():
        column = snake_key(key)
        if column in allowed:
            result[column] = value.strip() if isinstance(value, str) else value
    return result


def rows(connection, query, parameters=()):
    return [dict(row) for row in connection.execute(query, parameters).fetchall()]


class StudentStore:
    def __init__(self, database):
        self.database = database

    def scope(self, user, alias="s"):
        if user["role"] == "admin":
            return "1=1", []
        return (
            f"({alias}.owner_id = ? OR EXISTS(SELECT 1 FROM student_applications scoped_app WHERE scoped_app.student_id = {alias}.id AND scoped_app.owner_id = ?) "
            f"OR EXISTS(SELECT 1 FROM student_translations scoped_translation WHERE scoped_translation.student_id = {alias}.id AND scoped_translation.owner_id = ?) "
            f"OR EXISTS(SELECT 1 FROM student_visas scoped_visa WHERE scoped_visa.student_id = {alias}.id AND scoped_visa.owner_id = ?) "
            f"OR EXISTS(SELECT 1 FROM student_tasks scoped_task WHERE scoped_task.student_id = {alias}.id AND scoped_task.owner_id = ?))",
            [user["id"], user["id"], user["id"], user["id"], user["id"]],
        )

    def current(self, connection, user, student_id):
        scope, parameters = self.scope(user)
        row = connection.execute(f"SELECT s.*, users.name AS owner_name FROM students s LEFT JOIN users ON users.id = s.owner_id WHERE s.id = ? AND {scope}", [student_id, *parameters]).fetchone()
        if not row:
            raise AppError(404, "O‘quvchi topilmadi yoki ruxsatingiz yo‘q")
        return dict(row)

    def activity(self, connection, student_id, actor_id, action, field="", old="", new="", application_id=None, source="crm"):
        connection.execute(
            "INSERT INTO student_activities(student_id,application_id,actor_id,action,field_name,old_value,new_value,source,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (student_id, application_id, actor_id, action, field, str(old)[:4000], str(new)[:4000], source, utc_now()),
        )

    def detail(self, user, student_id):
        with self.database.connect() as connection:
            student = self.current(connection, user, student_id)
            result = {"student": student}
            for key, table in (("applications", "student_applications"), ("documents", "student_documents"), ("finances", "student_finances"), ("tasks", "student_tasks"), ("files", "student_files"), ("sourceLinks", "student_source_links")):
                result[key] = rows(connection, f"SELECT * FROM {table} WHERE student_id = ?", (student_id,))
            for key, table in (("translation", "student_translations"), ("visa", "student_visas"), ("departure", "student_departures")):
                row = connection.execute(f"SELECT * FROM {table} WHERE student_id = ?", (student_id,)).fetchone()
                result[key] = dict(row) if row else None
            result["history"] = rows(connection, "SELECT a.*,users.name AS actor_name FROM student_activities a LEFT JOIN users ON users.id = a.actor_id WHERE a.student_id = ? ORDER BY a.created_at DESC", (student_id,))
            next_task = connection.execute("SELECT * FROM student_tasks WHERE student_id = ? AND status = 'pending' ORDER BY due_at, id LIMIT 1", (student_id,)).fetchone()
            result["nextTask"] = dict(next_task) if next_task else None
            for link in result["sourceLinks"]:
                link["raw"] = json.loads(link.pop("raw_json"))
            return camelize(result)

    def list(self, user, filters=None):
        filters = filters or {}
        with self.database.connect() as connection:
            scope, parameters = self.scope(user)
            conditions = ["s.active = 1", scope]
            if filters.get("q"):
                query = f"%{filters['q'].casefold()}%"
                conditions.append("(LOWER(s.full_name) LIKE ? OR LOWER(s.student_uid) LIKE ? OR LOWER(s.phone) LIKE ?)")
                parameters.extend([query, query, query])
            direct = {"ownerId": "owner_id", "degree": "degree", "intakeSeason": "intake_season", "intakeYear": "intake_year", "overallStage": "overall_stage"}
            for key, column in direct.items():
                if filters.get(key) not in (None, "", "all"):
                    conditions.append(f"s.{column} = ?")
                    parameters.append(filters[key])
            if filters.get("documentsStatus") == "not_ready":
                conditions.append("s.documents_status <> 'ready'")
            elif filters.get("documentsStatus") not in (None, "", "all"):
                conditions.append("s.documents_status = ?")
                parameters.append(filters["documentsStatus"])
            if filters.get("university"):
                conditions.append("EXISTS(SELECT 1 FROM student_applications au WHERE au.student_id = s.id AND LOWER(au.university_name) LIKE ?)")
                parameters.append(f"%{filters['university'].casefold()}%")
            for key, column in APPLICATION_FILTERS.items():
                if filters.get(key) not in (None, "", "all"):
                    conditions.append(f"EXISTS(SELECT 1 FROM student_applications af WHERE af.student_id = s.id AND af.active = 1 AND af.{column} = ?)")
                    parameters.append(filters[key])
            if filters.get("tuitionFeeStatus") not in (None, "", "all"):
                conditions.append("EXISTS(SELECT 1 FROM student_finances tf WHERE tf.student_id = s.id AND tf.finance_type = 'tuition' AND tf.status = ?)")
                parameters.append(filters["tuitionFeeStatus"])
            if filters.get("visaStatus") not in (None, "", "all"):
                conditions.append("EXISTS(SELECT 1 FROM student_visas vs WHERE vs.student_id = s.id AND vs.status = ?)")
                parameters.append(filters["visaStatus"])
            if filters.get("deadline"):
                conditions.append("(EXISTS(SELECT 1 FROM student_applications ad WHERE ad.student_id = s.id AND substr(ad.application_deadline,1,10) = ?) OR EXISTS(SELECT 1 FROM student_tasks dt WHERE dt.student_id = s.id AND substr(dt.due_at,1,10) = ?))")
                parameters.extend([filters["deadline"], filters["deadline"]])
            if filters.get("deadlineFrom"):
                conditions.append("EXISTS(SELECT 1 FROM student_applications df WHERE df.student_id = s.id AND df.application_deadline >= ?)")
                parameters.append(filters["deadlineFrom"])
            if filters.get("deadlineTo"):
                conditions.append("EXISTS(SELECT 1 FROM student_applications dl WHERE dl.student_id = s.id AND dl.application_deadline <= ?)")
                parameters.append(filters["deadlineTo"])
            if filters.get("metric"):
                condition, extra = self.metric_condition(filters["metric"])
                conditions.append(condition)
                parameters.extend(extra)
            limit = min(max(int(filters.get("limit", 250)), 1), 1000)
            offset = max(int(filters.get("offset", 0)), 0)
            items = rows(connection, f"SELECT DISTINCT s.*,users.name AS owner_name FROM students s LEFT JOIN users ON users.id = s.owner_id WHERE {' AND '.join(conditions)} ORDER BY s.full_name LIMIT ? OFFSET ?", [*parameters, limit, offset])
            return camelize({"items": items, "count": len(items), "limit": limit, "offset": offset})

    def metric_condition(self, key):
        today = datetime.now(APP_TIMEZONE).date().isoformat()
        now = utc_now()
        conditions = {
            "total": ("1=1", []),
            "documentsMissing": ("EXISTS(SELECT 1 FROM student_documents md WHERE md.student_id = s.id AND md.required = 1 AND md.status IN ('missing','incomplete'))", []),
            "translationInProgress": ("EXISTS(SELECT 1 FROM student_translations mt WHERE mt.student_id = s.id AND (mt.translation_status IN ('submitted','in_progress') OR mt.apostille_status IN ('submitted','in_progress')))", []),
            "universityNotSubmitted": ("NOT EXISTS(SELECT 1 FROM student_applications mn WHERE mn.student_id = s.id AND mn.active = 1 AND mn.registration_status = 'registration_completed')", []),
            "registrationCompleted": ("EXISTS(SELECT 1 FROM student_applications mr WHERE mr.student_id = s.id AND mr.active = 1 AND mr.registration_status = 'registration_completed')", []),
            "mailNotSent": ("EXISTS(SELECT 1 FROM student_applications mm WHERE mm.student_id = s.id AND mm.active = 1 AND mm.document_send_status IN ('not_sent','ready_to_send'))", []),
            "interviewWaiting": ("EXISTS(SELECT 1 FROM student_applications mi WHERE mi.student_id = s.id AND mi.active = 1 AND mi.interview_status = 'scheduled')", []),
            "todayInterviews": ("EXISTS(SELECT 1 FROM student_applications mt WHERE mt.student_id = s.id AND mt.active = 1 AND substr(mt.interview_at,1,10) = ?)", [today]),
            "admissionWaiting": ("EXISTS(SELECT 1 FROM student_applications mw WHERE mw.student_id = s.id AND mw.active = 1 AND mw.admission_status = 'waiting')", []),
            "accepted": ("EXISTS(SELECT 1 FROM student_applications ma WHERE ma.student_id = s.id AND ma.active = 1 AND ma.admission_status = 'accepted')", []),
            "tuitionUnpaid": ("s.selected_application_id IS NOT NULL AND EXISTS(SELECT 1 FROM student_finances mf WHERE mf.student_id = s.id AND mf.finance_type = 'tuition' AND mf.status IN ('invoice_pending','invoice_received','payment_pending','partial'))", []),
            "visaInProgress": ("EXISTS(SELECT 1 FROM student_visas mv WHERE mv.student_id = s.id AND mv.status IN ('collecting_documents','documents_ready','ready_to_submit','submitted','waiting','reapplication'))", []),
            "visaApproved": ("EXISTS(SELECT 1 FROM student_visas mva WHERE mva.student_id = s.id AND mva.status = 'approved')", []),
            "visaRejected": ("EXISTS(SELECT 1 FROM student_visas mvr WHERE mvr.student_id = s.id AND mvr.status = 'rejected')", []),
            "todayTasks": ("EXISTS(SELECT 1 FROM student_tasks mtd WHERE mtd.student_id = s.id AND mtd.status = 'pending' AND substr(mtd.due_at,1,10) = ?)", [today]),
            "overdueTasks": ("EXISTS(SELECT 1 FROM student_tasks mo WHERE mo.student_id = s.id AND mo.status = 'pending' AND mo.due_at <> '' AND mo.due_at < ?)", [now]),
        }
        if key not in conditions:
            raise AppError(422, "Noma’lum dashboard kartochkasi")
        return conditions[key]

    def summary(self, user):
        scope, scope_parameters = self.scope(user)
        keys = ("total", "documentsMissing", "translationInProgress", "universityNotSubmitted", "registrationCompleted", "mailNotSent", "interviewWaiting", "todayInterviews", "admissionWaiting", "accepted", "tuitionUnpaid", "visaInProgress", "visaApproved", "visaRejected", "todayTasks", "overdueTasks")
        result = {}
        with self.database.connect() as connection:
            for key in keys:
                condition, extra = self.metric_condition(key)
                result[key] = connection.execute(f"SELECT COUNT(DISTINCT s.id) AS count FROM students s WHERE s.active = 1 AND {scope} AND {condition}", [*scope_parameters, *extra]).fetchone()["count"]
        return camelize(result)

    def computed_stage(self, connection, student_id):
        student = connection.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if student["stage_override"]:
            return student["overall_stage"]
        stage = "unknown"
        if student["contract_number"] and student["contract_date"]:
            stage = "contracted"
        total = connection.execute("SELECT COUNT(*) FROM student_documents WHERE student_id = ? AND required = 1", (student_id,)).fetchone()[0]
        ready = connection.execute("SELECT COUNT(*) FROM student_documents WHERE student_id = ? AND required = 1 AND status IN ('ready','complete','not_required')", (student_id,)).fetchone()[0]
        if total and total != ready:
            stage = "documents_collecting"
        if total and total == ready:
            stage = "translation_apostille"
        translation = connection.execute("SELECT * FROM student_translations WHERE student_id = ?", (student_id,)).fetchone()
        if translation and translation["translation_status"] in ("ready", "not_required") and translation["apostille_status"] in ("ready", "not_required"):
            stage = "university_applications"
        applications = rows(connection, "SELECT * FROM student_applications WHERE student_id = ? AND active = 1", (student_id,))
        if any(item["admission_status"] == "accepted" for item in applications):
            stage = "accepted"
        if student["selected_application_id"]:
            stage = "tuition_fee"
            if connection.execute("SELECT 1 FROM student_finances WHERE student_id = ? AND application_id = ? AND finance_type = 'tuition' AND status = 'university_confirmed'", (student_id, student["selected_application_id"])).fetchone():
                stage = "visa_process"
        visa = connection.execute("SELECT * FROM student_visas WHERE student_id = ?", (student_id,)).fetchone()
        if visa:
            if visa["status"] == "approved":
                stage = "visa_approved"
            elif visa["status"] not in ("", "unknown"):
                stage = "visa_process"
        departure = connection.execute("SELECT * FROM student_departures WHERE student_id = ?", (student_id,)).fetchone()
        if departure and (departure["arrived_at"] or departure["ticket_status"] == "departed"):
            stage = "departed"
        return stage

    def refresh_stage(self, connection, student_id, actor_id=None):
        current = connection.execute("SELECT overall_stage FROM students WHERE id = ?", (student_id,)).fetchone()
        stage = self.computed_stage(connection, student_id)
        if stage != current["overall_stage"]:
            connection.execute("UPDATE students SET overall_stage = ?, version = version + 1, updated_at = ? WHERE id = ?", (stage, utc_now(), student_id))
            self.activity(connection, student_id, actor_id, "overall_stage_changed", "overall_stage", current["overall_stage"], stage)

    def create(self, user, data):
        values = cleaned(data, STUDENT_FIELDS)
        if not values.get("full_name"):
            raise AppError(422, "O‘quvchining ism-familiyasi majburiy")
        owner_id = user["id"] if user["role"] != "admin" else data.get("ownerId", user["id"])
        with self.database.connect() as connection:
            if not self.database.postgres:
                connection.execute("BEGIN IMMEDIATE")
            student_uid = next_uid(connection, "STU", "student_uid_counter")
            timestamp = utc_now()
            columns = ["student_uid", "owner_id", *sorted(values), "created_at", "updated_at"]
            parameters = [student_uid, owner_id, *[values[key] for key in sorted(values)], timestamp, timestamp]
            connection.execute(f"INSERT INTO students({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", parameters)
            student_id = connection.execute("SELECT id FROM students WHERE student_uid = ?", (student_uid,)).fetchone()["id"]
            self.activity(connection, student_id, user["id"], "student_created", "student_uid", "", student_uid)
            self.refresh_stage(connection, student_id, user["id"])
            from .notification_service import sync_student_notifications
            sync_student_notifications(connection, student_id)
        return self.detail(user, student_id)

    def update(self, user, student_id, data):
        values = cleaned(data, STUDENT_FIELDS | {"owner_id", "selected_application_id", "overall_stage", "stage_override", "stage_override_reason"})
        with self.database.connect() as connection:
            if not self.database.postgres:
                connection.execute("BEGIN IMMEDIATE")
            current = self.current(connection, user, student_id)
            if data.get("version") is not None and int(data["version"]) != current["version"]:
                raise AppError(409, "O‘quvchi boshqa xodim tomonidan yangilandi")
            if "owner_id" in values and user["role"] != "admin":
                raise AppError(403, "Mas’ul xodimni faqat administrator o‘zgartiradi")
            if "selected_application_id" in values and values["selected_application_id"]:
                application = connection.execute("SELECT id,admission_status FROM student_applications WHERE id = ? AND student_id = ? AND active = 1", (values["selected_application_id"], student_id)).fetchone()
                if not application or application["admission_status"] != "accepted":
                    raise AppError(422, "Yakuniy universitet qabul qilinganlar orasidan tanlanadi")
            if "overall_stage" in values:
                if values["overall_stage"] not in STUDENT_STAGES:
                    raise AppError(422, "Umumiy status noto‘g‘ri")
                if user["role"] != "admin" and current["owner_id"] != user["id"]:
                    raise AppError(403, "Statusni faqat mas’ul xodim yoki administrator o‘zgartiradi")
                if not values.get("stage_override_reason"):
                    raise AppError(422, "Qo‘lda status o‘zgartirish sababini yozing")
                values["stage_override"] = 1
            elif values.get("stage_override") in (False, 0, "0"):
                values["stage_override"] = 0
                values["stage_override_reason"] = ""
            if values.get("documents_status") == "ready" and not values.get("documents_ready_at"):
                values["documents_ready_at"] = current.get("documents_ready_at") or utc_now()
            if not values:
                return self.detail(user, student_id)
            changed = {key: value for key, value in values.items() if current.get(key) != value}
            if not changed:
                return self.detail(user, student_id)
            assignments = ",".join(f"{key} = ?" for key in changed)
            connection.execute(f"UPDATE students SET {assignments},version=version+1,updated_at=? WHERE id=?", [*changed.values(), utc_now(), student_id])
            for key, value in changed.items():
                self.activity(connection, student_id, user["id"], "student_field_updated", key, current.get(key, ""), value)
            if values.get("documents_status") == "ready":
                from .student_automation import ensure_university_applications
                ensure_university_applications(connection, user["id"], student_id)
            self.refresh_stage(connection, student_id, user["id"])
            from .notification_service import sync_student_notifications
            sync_student_notifications(connection, student_id)
        return self.detail(user, student_id)

    def update_workflow(self, user, student_id, data):
        status = str(data.get("status") or "")
        allowed = {"ready", "registration_required", "u1_registered", "u2_registered", "u3_registered"}
        if status not in allowed:
            raise AppError(422, "O‘quvchi holati noto‘g‘ri")
        with self.database.connect() as connection:
            if not self.database.postgres:
                connection.execute("BEGIN IMMEDIATE")
            student = self.current(connection, user, student_id)
            timestamp = utc_now()
            student_changes = {}
            if student["documents_status"] != "ready":
                student_changes["documents_status"] = "ready"
            if not student["documents_ready_at"]:
                student_changes["documents_ready_at"] = timestamp
            if student_changes:
                assignments = ",".join(f"{key} = ?" for key in student_changes)
                connection.execute(f"UPDATE students SET {assignments},version=version+1,updated_at=? WHERE id=?", [*student_changes.values(), timestamp, student_id])
                for key, value in student_changes.items():
                    self.activity(connection, student_id, user["id"], "student_field_updated", key, student.get(key, ""), value)
            from .student_automation import ensure_university_applications
            ensure_university_applications(connection, user["id"], student_id)
            if status.startswith("u") and status.endswith("_registered"):
                slot = int(status[1])
                application = connection.execute("SELECT * FROM student_applications WHERE student_id = ? AND university_slot = ?", (student_id, slot)).fetchone()
                changes = {}
                if application["registration_status"] != "registration_completed":
                    changes["registration_status"] = "registration_completed"
                    if not application["registration_submitted_at"]:
                        changes["registration_submitted_at"] = timestamp
                    if application["pipeline_stage"] == "registration_required":
                        changes["pipeline_stage"] = "registered"
                if changes:
                    assignments = ",".join(f"{key} = ?" for key in changes)
                    connection.execute(f"UPDATE student_applications SET {assignments},version=version+1,updated_at=? WHERE id=?", [*changes.values(), timestamp, application["id"]])
                    for key, value in changes.items():
                        self.activity(connection, student_id, user["id"], "application_registration_updated", key, application[key], value, application["id"])
            self.refresh_stage(connection, student_id, user["id"])
            from .notification_service import sync_student_notifications
            sync_student_notifications(connection, student_id)
        return self.detail(user, student_id)

    def save_application(self, user, student_id, data, application_id=None):
        values = cleaned(data, APPLICATION_FIELDS | {"version"})
        with self.database.connect() as connection:
            if not self.database.postgres:
                connection.execute("BEGIN IMMEDIATE")
            student = self.current(connection, user, student_id)
            current = None
            if application_id:
                row = connection.execute("SELECT * FROM student_applications WHERE id = ? AND student_id = ?", (application_id, student_id)).fetchone()
                if not row:
                    raise AppError(404, "Application topilmadi")
                current = dict(row)
                if values.get("version") is not None and int(values["version"]) != current["version"]:
                    raise AppError(409, "Application boshqa xodim tomonidan yangilandi")
                if user["role"] != "admin" and current["owner_id"] not in (user["id"], student["owner_id"]):
                    raise AppError(403, "Bu application’ni tahrirlashga ruxsatingiz yo‘q")
            if "owner_id" in values and user["role"] != "admin" and values["owner_id"] != user["id"]:
                raise AppError(403, "Application mas’ulini o‘zingizdan boshqaga biriktira olmaysiz")
            values.pop("version", None)
            from .student_automation import derive_pipeline_stage, stage_values
            if "pipeline_stage" in values:
                mapped = stage_values(values.pop("pipeline_stage"), current or {}, utc_now())
                mapped.update(values)
                values = mapped
            elif current:
                values["pipeline_stage"] = derive_pipeline_stage({**current, **values})
            else:
                values["pipeline_stage"] = derive_pipeline_stage(values)
            if application_id is None:
                slot = values.get("university_slot")
                if slot not in (1, 2, 3):
                    raise AppError(422, "University slot 1, 2 yoki 3 bo‘lishi kerak")
                if not values.get("university_name"):
                    raise AppError(422, "Universitet nomi majburiy")
                if connection.execute("SELECT 1 FROM student_applications WHERE student_id = ? AND university_slot = ?", (student_id, slot)).fetchone():
                    raise AppError(409, "Bu slotda universitet allaqachon mavjud")
                application_uid = next_uid(connection, "APP", "student_application_uid_counter")
                timestamp = utc_now()
                owner_id = values.pop("owner_id", student["owner_id"] or user["id"])
                columns = ["application_uid", "student_id", "owner_id", *sorted(values), "created_at", "updated_at"]
                parameters = [application_uid, student_id, owner_id, *[values[key] for key in sorted(values)], timestamp, timestamp]
                connection.execute(f"INSERT INTO student_applications({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", parameters)
                application_id = connection.execute("SELECT id FROM student_applications WHERE application_uid = ?", (application_uid,)).fetchone()["id"]
                self.activity(connection, student_id, user["id"], "application_created", "application_uid", "", application_uid, application_id)
            else:
                changed = {key: value for key, value in values.items() if current.get(key) != value}
                if changed:
                    assignments = ",".join(f"{key} = ?" for key in changed)
                    connection.execute(f"UPDATE student_applications SET {assignments},version=version+1,updated_at=? WHERE id=?", [*changed.values(), utc_now(), application_id])
                    for key, value in changed.items():
                        self.activity(connection, student_id, user["id"], "application_field_updated", key, current.get(key, ""), value, application_id)
            if values.get("active") == 0 and student["selected_application_id"] == application_id:
                connection.execute("UPDATE students SET selected_application_id = NULL,version = version + 1,updated_at = ? WHERE id = ?", (utc_now(), student_id))
                self.activity(connection, student_id, user["id"], "selected_application_cleared", "selected_application_id", application_id, "")
            self.refresh_stage(connection, student_id, user["id"])
            from .notification_service import sync_student_notifications
            sync_student_notifications(connection, student_id)
        return self.detail(user, student_id)

    def save_section(self, user, student_id, section, data, record_id=None):
        if section not in SECTION_FIELDS:
            raise AppError(404, "Bo‘lim topilmadi")
        allowed, table = SECTION_FIELDS[section]
        values = cleaned(data, allowed)
        with self.database.connect() as connection:
            if not self.database.postgres:
                connection.execute("BEGIN IMMEDIATE")
            self.current(connection, user, student_id)
            current = None
            if section in ("translation", "visa", "departure"):
                row = connection.execute(f"SELECT * FROM {table} WHERE student_id = ?", (student_id,)).fetchone()
                current = dict(row) if row else None
                record_id = current["id"] if current else None
            elif record_id:
                row = connection.execute(f"SELECT * FROM {table} WHERE id = ? AND student_id = ?", (record_id, student_id)).fetchone()
                if not row:
                    raise AppError(404, "Yozuv topilmadi")
                current = dict(row)
            if section == "documents" and not current and not values.get("document_type"):
                raise AppError(422, "Hujjat turi majburiy")
            if section == "finances" and not current and not values.get("finance_type"):
                raise AppError(422, "Moliyaviy yozuv turi majburiy")
            if values.get("application_id") and not connection.execute("SELECT 1 FROM student_applications WHERE id = ? AND student_id = ?", (values["application_id"], student_id)).fetchone():
                raise AppError(422, "Application bu o‘quvchiga tegishli emas")
            if section == "finances" and any(key in values for key in ("amount", "amount_paid", "scholarship_amount")):
                merged = {**(current or {}), **values}
                amount = Decimal(str(merged.get("amount") or 0))
                paid = Decimal(str(merged.get("amount_paid") or 0))
                scholarship = Decimal(str(merged.get("scholarship_amount") or 0))
                values["remaining_amount"] = str(max(Decimal("0"), amount - paid - scholarship))
            timestamp = utc_now()
            if current:
                changed = {key: value for key, value in values.items() if current.get(key) != value}
                if changed:
                    assignments = ",".join(f"{key} = ?" for key in changed)
                    connection.execute(f"UPDATE {table} SET {assignments},updated_at=? WHERE id=?", [*changed.values(), timestamp, current["id"]])
            else:
                columns = ["student_id", *sorted(values), "updated_at"] if section in ("translation", "visa", "departure", "documents") else ["student_id", *sorted(values), "created_at", "updated_at"]
                parameters = [student_id, *[values[key] for key in sorted(values)], timestamp] if section in ("translation", "visa", "departure", "documents") else [student_id, *[values[key] for key in sorted(values)], timestamp, timestamp]
                connection.execute(f"INSERT INTO {table}({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", parameters)
                record_id = connection.execute("SELECT id FROM {} WHERE student_id = ? ORDER BY id DESC LIMIT 1".format(table), (student_id,)).fetchone()["id"]
            self.activity(connection, student_id, user["id"], f"{section}_saved", "data", current or "", json.dumps(values, default=str, ensure_ascii=False))
            if section == "documents":
                from .student_automation import sync_documents_state
                sync_documents_state(connection, user["id"], student_id)
            self.refresh_stage(connection, student_id, user["id"])
            from .notification_service import sync_student_notifications
            sync_student_notifications(connection, student_id)
        return self.detail(user, student_id)

    def save_task(self, user, student_id, data, task_id=None):
        values = cleaned(data, {"application_id", "title", "due_at", "status", "owner_id", "completed_at"})
        with self.database.connect() as connection:
            if not self.database.postgres:
                connection.execute("BEGIN IMMEDIATE")
            student = self.current(connection, user, student_id)
            current = None
            if task_id:
                row = connection.execute("SELECT * FROM student_tasks WHERE id = ? AND student_id = ?", (task_id, student_id)).fetchone()
                if not row:
                    raise AppError(404, "Vazifa topilmadi")
                current = dict(row)
            if values.get("application_id") and not connection.execute("SELECT 1 FROM student_applications WHERE id = ? AND student_id = ?", (values["application_id"], student_id)).fetchone():
                raise AppError(422, "Application bu o‘quvchiga tegishli emas")
            if not current and not values.get("title"):
                raise AppError(422, "Keyingi vazifa matni majburiy")
            if values.get("status") == "done" and not values.get("completed_at"):
                values["completed_at"] = utc_now()
            if values.get("status") == "pending":
                values["completed_at"] = None
            timestamp = utc_now()
            if current:
                changed = {key: value for key, value in values.items() if current.get(key) != value}
                if changed:
                    assignments = ",".join(f"{key} = ?" for key in changed)
                    connection.execute(f"UPDATE student_tasks SET {assignments},updated_at=? WHERE id=?", [*changed.values(), timestamp, task_id])
                    self.activity(connection, student_id, user["id"], "task_updated", "data", current, json.dumps(values, ensure_ascii=False))
            else:
                owner_id = values.pop("owner_id", student["owner_id"] or user["id"])
                columns = ["student_id", "owner_id", "created_by", *sorted(values), "created_at", "updated_at"]
                parameters = [student_id, owner_id, user["id"], *[values[key] for key in sorted(values)], timestamp, timestamp]
                connection.execute(f"INSERT INTO student_tasks({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", parameters)
                self.activity(connection, student_id, user["id"], "task_created", "title", "", values["title"])
            self.refresh_stage(connection, student_id, user["id"])
            from .notification_service import sync_student_notifications
            sync_student_notifications(connection, student_id)
        return self.detail(user, student_id)

    def import_review(self, user):
        if user["role"] != "admin":
            raise AppError(403, "Import konfliktlarini faqat administrator ko‘radi")
        with self.database.connect() as connection:
            items = rows(connection, "SELECT * FROM student_import_rows WHERE identity_status <> 'imported' ORDER BY identity_status, sheet_name, source_row")
            for item in items:
                item["raw"] = json.loads(item.pop("raw_json"))
            return camelize({"items": items, "count": len(items)})

    def register_file(self, user, student_id, data):
        required = ("storage_key", "original_name", "mime_type", "size_bytes", "category")
        values = cleaned(data, set(required) | {"application_id"})
        if any(key not in values for key in required):
            raise AppError(422, "Fayl metadata’si to‘liq emas")
        with self.database.connect() as connection:
            self.current(connection, user, student_id)
            if values.get("application_id") and not connection.execute("SELECT 1 FROM student_applications WHERE id = ? AND student_id = ?", (values["application_id"], student_id)).fetchone():
                raise AppError(422, "Application bu o‘quvchiga tegishli emas")
            timestamp = utc_now()
            connection.execute(
                "INSERT INTO student_files(student_id,application_id,category,storage_key,original_name,mime_type,size_bytes,uploaded_by,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (student_id, values.get("application_id"), values["category"], values["storage_key"], values["original_name"], values["mime_type"], int(values["size_bytes"]), user["id"], timestamp),
            )
            file_id = connection.execute("SELECT id FROM student_files WHERE storage_key = ?", (values["storage_key"],)).fetchone()["id"]
            self.activity(connection, student_id, user["id"], "file_uploaded", "storage_key", "", values["storage_key"], values.get("application_id"))
            row = connection.execute("SELECT * FROM student_files WHERE id = ?", (file_id,)).fetchone()
            return camelize(dict(row))

    def file_detail(self, user, file_id):
        with self.database.connect() as connection:
            scope, parameters = self.scope(user)
            row = connection.execute(f"SELECT f.* FROM student_files f JOIN students s ON s.id = f.student_id WHERE f.id = ? AND {scope}", [file_id, *parameters]).fetchone()
            if not row:
                raise AppError(404, "Fayl topilmadi yoki ruxsatingiz yo‘q")
            return camelize(dict(row))
