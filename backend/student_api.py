from .database import AppError

BASE_PATH = "/api/student-records"


def dispatch_student_api(database, session, method, path, query=None, data=None):
    raise AppError(404, "Student bo‘limi o‘chirilgan")
