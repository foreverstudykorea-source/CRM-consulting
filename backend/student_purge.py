import json

from .database import utc_now

PURGE_KEY = "student_data_purge_v1"
STUDENT_TABLES = (
    "student_notifications", "student_files", "student_activities", "student_tasks",
    "student_finances", "student_visas", "student_departures", "student_documents",
    "student_translations", "student_applications", "student_source_links",
    "student_import_rows", "students",
)


def purge_student_data(database, delete_blobs=None):
    with database.connect() as connection:
        existing = connection.execute("SELECT value FROM settings WHERE key = ?", (PURGE_KEY,)).fetchone()
        if existing:
            return {"purged": False, **json.loads(existing["value"])}
        file_keys = [row["storage_key"] for row in connection.execute("SELECT storage_key FROM student_files").fetchall()]
        student_count = connection.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    if file_keys and delete_blobs is None:
        from vercel.blob import sync as blob
        delete_blobs = blob.delete_blob
    for key in file_keys:
        try:
            delete_blobs(key)
        except Exception as error:
            if type(error).__name__ != "BlobNotFoundError":
                raise
    result = {"purgedAt": utc_now(), "studentsDeleted": student_count, "filesDeleted": len(file_keys)}
    with database.connect() as connection:
        for table in STUDENT_TABLES:
            connection.execute(f"DELETE FROM {table}")
        connection.execute("DELETE FROM settings WHERE key IN ('student_uid_counter','student_application_uid_counter','student_data_purge_error')")
        connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (PURGE_KEY, json.dumps(result)))
    return {"purged": True, **result}


def purge_status(database):
    with database.connect() as connection:
        row = connection.execute("SELECT value FROM settings WHERE key = ?", (PURGE_KEY,)).fetchone()
        error = connection.execute("SELECT value FROM settings WHERE key = 'student_data_purge_error'").fetchone()
        students = connection.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        files = connection.execute("SELECT COUNT(*) FROM student_files").fetchone()[0]
    result = {"purged": bool(row), "studentsRemaining": students, "filesRemaining": files, "purgeError": error["value"] if error else ""}
    if row:
        result.update(json.loads(row["value"]))
    return result
