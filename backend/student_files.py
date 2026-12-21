import re
from uuid import uuid4

from .database import AppError
from .student_store import StudentStore

MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf", "image/jpeg", "image/png", "image/webp", "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def safe_filename(value):
    name = str(value or "document").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]+", "", name)
    name = re.sub(r"[^\w.\- ()]+", "_", name, flags=re.UNICODE).strip(". ")
    return (name or "document")[:120]


def validate_file(content, content_type):
    if not content:
        raise AppError(422, "Fayl bo‘sh")
    if len(content) > MAX_FILE_SIZE:
        raise AppError(413, "Fayl hajmi 10 MB dan oshmasligi kerak")
    if content_type not in ALLOWED_TYPES:
        raise AppError(422, "Faqat PDF, DOC, DOCX, JPG, PNG yoki WEBP fayl yuklash mumkin")
    signatures = {
        "application/pdf": content.startswith(b"%PDF"),
        "image/jpeg": content.startswith(b"\xff\xd8\xff"),
        "image/png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": content.startswith(b"RIFF") and content[8:12] == b"WEBP",
    }
    if content_type in signatures and not signatures[content_type]:
        raise AppError(422, "Fayl turi uning ichki formatiga mos emas")


def blob_error(error):
    name = type(error).__name__
    if name == "BlobNotFoundError":
        return AppError(404, "Fayl topilmadi")
    if name in ("BlobCredentialsError", "BlobStoreNotFoundError"):
        return AppError(503, "Xususiy fayl ombori sozlanmagan")
    return AppError(502, f"Fayl ombori xatosi: {name}")


async def upload_student_file(database, session, student_id, filename, content, content_type, category="document", application_id=None):
    from vercel import blob

    content_type = (content_type or "").split(";", 1)[0].lower()
    validate_file(content, content_type)
    store = StudentStore(database)
    with database.connect() as connection:
        store.current(connection, session["user"], student_id)
    pathname = f"students/{student_id}/{uuid4().hex}/{safe_filename(filename)}"
    try:
        uploaded = await blob.put_blob(pathname, content, access="private", content_type=content_type, add_random_suffix=False)
    except blob.BlobError as error:
        raise blob_error(error)
    try:
        return store.register_file(session["user"], student_id, {
            "storageKey": uploaded.pathname,
            "originalName": safe_filename(filename),
            "mimeType": uploaded.content_type or content_type,
            "sizeBytes": len(content),
            "category": category,
            "applicationId": application_id,
        })
    except Exception:
        await blob.delete_blob(uploaded.pathname)
        raise


async def download_student_file(database, session, file_id):
    from vercel import blob

    store = StudentStore(database)
    metadata = store.file_detail(session["user"], file_id)
    try:
        result = await blob.get_blob(metadata["storageKey"], access="private")
    except blob.BlobError as error:
        raise blob_error(error)
    return result.body, metadata


def download_student_file_sync(database, session, file_id):
    from vercel.blob import sync as blob

    store = StudentStore(database)
    metadata = store.file_detail(session["user"], file_id)
    try:
        result = blob.get_blob(metadata["storageKey"], access="private")
    except blob.BlobError as error:
        raise blob_error(error)
    return result.body, metadata
