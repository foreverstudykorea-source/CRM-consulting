from .database import AppError
from .student_store import StudentStore

BASE_PATH = "/api/student-records"


def query_values(query):
    return {key: values[0] for key, values in query.items() if values}


def dispatch_student_api(database, session, method, path, query=None, data=None):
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
    if segments == ["import-review"] and method == "GET":
        return 200, store.import_review(user)
    if len(segments) == 1 and segments[0].isdigit():
        student_id = int(segments[0])
        if method == "GET":
            return 200, store.detail(user, student_id)
        if method == "PATCH":
            return 200, store.update(user, student_id, data or {})
    if len(segments) == 2 and segments[0].isdigit():
        student_id = int(segments[0])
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
