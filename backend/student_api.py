from .database import AppError
from .student_store import StudentStore

BASE_PATH = "/api/student-records"


def query_values(query):
    return {key: values[0] for key, values in query.items() if values}


def dispatch_student_api(database, session, method, path, query=None, data=None):
    path = path.rstrip("/") or "/"
    store = StudentStore(database)
    user = session["user"]
    query = query_values(query or {})
    if path == BASE_PATH:
        if method == "GET":
            return 200, store.list(user, query)
        if method == "POST":
            return 201, store.create(user, data or {})
    segments = path[len(BASE_PATH):].strip("/").split("/") if path.startswith(BASE_PATH) else []
    if segments == ["summary"] and method == "GET":
        return 200, store.summary(user)
    if segments == ["main-board"] and method == "GET":
        from .student_boards import main_board
        return 200, main_board(database, user)
    if segments == ["university-board"] and method == "GET":
        from .student_boards import university_board
        return 200, university_board(database, user, query)
    if segments == ["universities"]:
        from .student_boards import universities
        if method == "GET":
            return 200, universities(database, user)
        if method == "POST":
            return 201, universities(database, user, data or {})
    if segments == ["branches"]:
        from .student_boards import branches
        if method == "GET":
            return 200, branches(database, user)
        if method == "POST":
            return 201, branches(database, user, data or {})
    if segments == ["notification-settings"]:
        from .notification_service import notification_settings
        if method == "GET":
            return 200, notification_settings(database, user)
        if method in ("PUT", "PATCH"):
            return 200, notification_settings(database, user, data or {})
    if segments == ["import-review"] and method == "GET":
        return 200, store.import_review(user)
    if segments == ["import-ready"] and method == "POST":
        if user["role"] != "admin":
            raise AppError(403, "Import faqat administrator uchun")
        from .student_importer import import_ready_students
        from .student_migration import snapshot_sources, write_dry_run
        sources = snapshot_sources()
        backup = write_dry_run(None, sources)
        return 200, {"backup": backup, "import": import_ready_students(database, sources)}
    if len(segments) == 3 and segments[0] == "notifications" and segments[1].isdigit() and segments[2] == "complete" and method == "POST":
        from .notification_service import complete_notification
        return 200, complete_notification(database, user, int(segments[1]))
    if len(segments) == 1 and segments[0].isdigit():
        student_id = int(segments[0])
        if method == "GET":
            return 200, store.detail(user, student_id)
        if method == "PATCH":
            return 200, store.update(user, student_id, data or {})
    if len(segments) == 2 and segments[0].isdigit():
        student_id = int(segments[0])
        if segments[1] == "workflow" and method == "PATCH":
            return 200, store.update_workflow(user, student_id, data or {})
        if segments[1] == "applications" and method == "POST":
            return 201, store.save_application(user, student_id, data or {})
        if segments[1] == "tasks" and method == "POST":
            return 201, store.save_task(user, student_id, data or {})
    if len(segments) == 3 and segments[0].isdigit():
        student_id = int(segments[0])
        if segments[1] == "sections" and method == "POST":
            return 201, store.save_section(user, student_id, segments[2], data or {})
        if segments[1] == "applications" and segments[2].isdigit() and method == "PATCH":
            return 200, store.save_application(user, student_id, data or {}, int(segments[2]))
        if segments[1] == "tasks" and segments[2].isdigit() and method == "PATCH":
            return 200, store.save_task(user, student_id, data or {}, int(segments[2]))
    if len(segments) == 4 and segments[0].isdigit() and segments[1] == "sections" and segments[3].isdigit() and method == "PATCH":
        return 200, store.save_section(user, int(segments[0]), segments[2], data or {}, int(segments[3]))
    raise AppError(404, "Student API manzili topilmadi")
