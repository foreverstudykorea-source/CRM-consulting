import json

from .database import AppError, utc_now
from .notification_service import sync_student_notifications
from .student_store import StudentStore, camelize, rows


def main_board(database, user):
    store = StudentStore(database)
    with database.connect() as connection:
        scope, parameters = store.scope(user)
        students = rows(connection, f"SELECT s.*,users.name AS owner_name FROM students s LEFT JOIN users ON users.id = s.owner_id WHERE s.active = 1 AND {scope} ORDER BY s.full_name", parameters)
        ids = [student["id"] for student in students]
        for student in students:
            if student["documents_status"] == "ready":
                from .student_automation import ensure_university_applications
                ensure_university_applications(connection, user["id"], student["id"])
            sync_student_notifications(connection, student["id"])
        if not ids:
            return {"students": [], "applications": [], "notifications": [], "slots": [], "finances": [], "visas": [], "departures": [], "tasks": [], "documents": [], "summary": store.summary(user)}
        placeholders = ",".join("?" for _ in ids)
        applications = rows(connection, f"SELECT * FROM student_applications WHERE active = 1 AND student_id IN ({placeholders}) ORDER BY student_id,university_slot", ids)
        notifications = rows(connection, f"SELECT n.*,a.university_slot,a.university_name,users.name AS owner_name FROM student_notifications n LEFT JOIN student_applications a ON a.id = n.application_id LEFT JOIN users ON users.id = n.owner_id WHERE n.student_id IN ({placeholders}) AND n.status = 'active' ORDER BY CASE n.priority WHEN 'red' THEN 1 WHEN 'orange' THEN 2 WHEN 'blue' THEN 3 ELSE 4 END,n.due_at,n.id", ids)
        slots = []
        for slot in (1, 2, 3):
            application_ids = [application["id"] for application in applications if application["university_slot"] == slot]
            slots.append({
                "slot": slot,
                "applications": len(application_ids),
                "openNotifications": sum(1 for notification in notifications if notification["application_id"] in application_ids),
            })
        related = {}
        for key, table in (("finances", "student_finances"), ("visas", "student_visas"), ("departures", "student_departures"), ("tasks", "student_tasks"), ("documents", "student_documents")):
            related[key] = rows(connection, f"SELECT * FROM {table} WHERE student_id IN ({placeholders})", ids)
        return camelize({"students": students, "applications": applications, "notifications": notifications, "slots": slots, "summary": store.summary(user), **related})


def university_board(database, user, filters):
    store = StudentStore(database)
    slot = int(filters.get("slot", 1))
    if slot not in (1, 2, 3):
        raise AppError(422, "University slot 1, 2 yoki 3 bo‘lishi kerak")
    with database.connect() as connection:
        scope, parameters = store.scope(user, "s")
        conditions = ["a.active = 1", "a.university_slot = ?", "s.active = 1", scope]
        parameters.append(slot)
        if filters.get("q"):
            query = f"%{filters['q'].casefold()}%"
            conditions.append("(LOWER(s.full_name) LIKE ? OR LOWER(s.phone) LIKE ? OR LOWER(a.university_name) LIKE ?)")
            parameters.extend([query, query, query])
        if filters.get("university"):
            conditions.append("LOWER(a.university_name) LIKE ?")
            parameters.append(f"%{filters['university'].casefold()}%")
        for key, column in (("degree", "s.degree"), ("intakeSeason", "s.intake_season"), ("intakeYear", "s.intake_year"), ("ownerId", "s.owner_id"), ("branchId", "s.branch_id"), ("stage", "a.pipeline_stage")):
            if filters.get(key) not in (None, "", "all"):
                conditions.append(f"{column} = ?")
                parameters.append(filters[key])
        if filters.get("interviewDate"):
            conditions.append("substr(a.interview_at,1,10) = ?")
            parameters.append(filters["interviewDate"])
        if filters.get("registrationDeadline"):
            conditions.append("substr(a.application_deadline,1,10) = ?")
            parameters.append(filters["registrationDeadline"])
        if filters.get("metric") in ("accepted", "rejected"):
            conditions.append("a.pipeline_stage = ?")
            parameters.append(filters["metric"])
        elif filters.get("metric") in ("todayTasks", "overdueTasks"):
            condition, extra = store.metric_condition(filters["metric"])
            conditions.append(condition)
            parameters.extend(extra)
        where = " AND ".join(conditions)
        items = rows(connection, f"SELECT a.*,s.student_uid,s.full_name,s.phone,s.degree AS student_degree,s.intake_season,s.intake_year,s.branch_id,s.owner_id AS student_owner_id,users.name AS owner_name FROM student_applications a JOIN students s ON s.id = a.student_id LEFT JOIN users ON users.id = COALESCE(a.owner_id,s.owner_id) WHERE {where} ORDER BY COALESCE(NULLIF(a.application_deadline,''),NULLIF(a.interview_at,''),s.full_name),s.full_name", parameters)
        counts = {row["pipeline_stage"]: row["count"] for row in connection.execute(f"SELECT a.pipeline_stage,COUNT(*) AS count FROM student_applications a JOIN students s ON s.id = a.student_id WHERE {where} GROUP BY a.pipeline_stage", parameters).fetchall()}
        for item in items:
            sync_student_notifications(connection, item["student_id"])
        return camelize({"items": items, "stageCounts": counts, "total": len(items), "slot": slot})


def universities(database, user, data=None):
    with database.connect() as connection:
        if data is not None:
            if user["role"] != "admin":
                raise AppError(403, "Universitet qo‘shish faqat administrator uchun")
            name = str(data.get("name", "")).strip()
            if not name:
                raise AppError(422, "Universitet nomi majburiy")
            timestamp = utc_now()
            connection.execute(
                "INSERT INTO universities(name,country,city,degrees,tracks,created_at,updated_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET country=excluded.country,city=excluded.city,degrees=excluded.degrees,tracks=excluded.tracks,active=1,updated_at=excluded.updated_at",
                (name, str(data.get("country", "Korea")).strip(), str(data.get("city", "")).strip(), json.dumps(data.get("degrees", [])), json.dumps(data.get("tracks", [])), timestamp, timestamp),
            )
        query = str(data.get("q", "")).casefold() if data else ""
        if query:
            items = rows(connection, "SELECT * FROM universities WHERE active = 1 AND LOWER(name) LIKE ? ORDER BY name LIMIT 100", (f"%{query}%",))
        else:
            items = rows(connection, "SELECT * FROM universities WHERE active = 1 ORDER BY name LIMIT 100")
        for item in items:
            item["degrees"] = json.loads(item["degrees"])
            item["tracks"] = json.loads(item["tracks"])
        return camelize({"items": items})


def branches(database, user, data=None):
    with database.connect() as connection:
        if data is not None:
            if user["role"] != "admin":
                raise AppError(403, "Filial qo‘shish faqat administrator uchun")
            name = str(data.get("name", "")).strip()
            if not name:
                raise AppError(422, "Filial nomi majburiy")
            timestamp = utc_now()
            connection.execute("INSERT INTO branches(name,created_at,updated_at) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET active=1,updated_at=excluded.updated_at", (name, timestamp, timestamp))
        return camelize({"items": rows(connection, "SELECT * FROM branches WHERE active = 1 ORDER BY name")})
