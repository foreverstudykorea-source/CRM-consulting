import json

from .database import utc_now

PURGE_KEY = "student_data_purge_v1"
PENDING_KEY = "student_data_purge_blob_pending"
STUDENT_TABLES = (
    "student_notifications", "student_files", "student_activities", "student_tasks",
    "student_finances", "student_visas", "student_departures", "student_documents",
    "student_translations", "student_applications", "student_source_links",
    "student_import_rows", "students",
)


def purge_student_data(database, delete_blobs=None):
    with database.connect() as connection:
        existing = connection.execute("SELECT value FROM settings WHERE key = ?", (PURGE_KEY,)).fetchone()
        pending = connection.execute("SELECT value FROM settings WHERE key = ?", (PENDING_KEY,)).fetchone()
        existing_result = json.loads(existing["value"]) if existing else {}
        if existing and not pending:
            return {"purged": False, **existing_result}
        if pending:
            file_keys = json.loads(pending["value"])
        else:
            file_keys = [row["storage_key"] for row in connection.execute("SELECT storage_key FROM student_files").fetchall()]
        student_count = 0 if existing else connection.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    if file_keys and delete_blobs is None:
        from vercel.blob import sync as blob
        delete_blobs = blob.delete_blob
    failed_keys = []
    deleted_count = 0
    error_name = ""
    for key in file_keys:
        try:
            delete_blobs(key)
            deleted_count += 1
        except Exception as error:
            if type(error).__name__ == "BlobNotFoundError":
                deleted_count += 1
            else:
                failed_keys.append(key)
                error_name = type(error).__name__
    result = {
        **existing_result,
        "purgedAt": existing_result.get("purgedAt", utc_now()),
        "studentsDeleted": existing_result.get("studentsDeleted", student_count),
        "filesDeleted": existing_result.get("filesDeleted", 0) + deleted_count,
        "blobFilesPending": len(failed_keys),
        "purgeError": error_name,
    }
    with database.connect() as connection:
        for table in STUDENT_TABLES:
            connection.execute(f"DELETE FROM {table}")
        connection.execute("DELETE FROM settings WHERE key IN ('student_uid_counter','student_application_uid_counter')")
        connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (PURGE_KEY, json.dumps(result)))
        if failed_keys:
            connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (PENDING_KEY, json.dumps(failed_keys)))
            connection.execute("INSERT INTO settings(key,value) VALUES ('student_data_purge_error',?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (error_name,))
        else:
            connection.execute("DELETE FROM settings WHERE key IN (?,?)", (PENDING_KEY, "student_data_purge_error"))
    return {"purged": not failed_keys, **result}


def purge_status(database):
    with database.connect() as connection:
        row = connection.execute("SELECT value FROM settings WHERE key = ?", (PURGE_KEY,)).fetchone()
        pending = connection.execute("SELECT value FROM settings WHERE key = ?", (PENDING_KEY,)).fetchone()
        error = connection.execute("SELECT value FROM settings WHERE key = 'student_data_purge_error'").fetchone()
        students = connection.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        files = connection.execute("SELECT COUNT(*) FROM student_files").fetchone()[0]
    pending_count = len(json.loads(pending["value"])) if pending else 0
    result = {
        "purged": bool(row) and not pending_count,
        "databasePurged": bool(row),
        "studentsRemaining": students,
        "filesRemaining": files,
        "blobFilesPending": pending_count,
        "purgeError": error["value"] if error else "",
    }
    if row:
        result.update(json.loads(row["value"]))
    return result
