import csv
import io
import json
import mimetypes
import threading
import time
import traceback
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from .assistant import answer as assistant_answer
from .config import APP_ENV, BASE_DIR, SESSION_COOKIE_SECURE, SESSION_TTL_SECONDS, WEBHOOK_SECRET
from .database import AppError, Database
from .exports import report_csv as build_report_csv
from .security import clear_session_cookie, constant_time_equal, session_cookie, verify_password
from .student_purge import purge_status
from .sheets_sync import all_sync_status, sync_all_lead_sheets
from .student_api import BASE_PATH as STUDENT_API_PATH, dispatch_student_api
from .student_files import MAX_FILE_SIZE, download_student_file, upload_student_file

STATIC_FILES = {"index.html", "styles.css", "theme.css", "theme.js", "app.js",  "auth.js", "api.js", "favicon.svg", "forever-study.png", "favicon.png", "favicon.ico", "manifest.webmanifest", "sw.js", "offline.html", "pwa-192.png", "pwa-512.png"}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: https://images.unsplash.com; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
}

database = Database()
startup_error = None
login_attempts = {}
rate_lock = threading.Lock()


@asynccontextmanager
async def lifespan(application):
    global startup_error
    try:
        database.initialize()
        startup_error = None
    except Exception as error:
        startup_error = error
        traceback.print_exc()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        response.headers[key] = value
    return response


def json_response(status, data, extra=None):
    return JSONResponse(status_code=status, content=data, headers={"Cache-Control": "no-store", **(extra or {})})


def database_error_code(error):
    detail = str(error).lower()
    if "password authentication failed" in detail:
        return "database-authentication-failed"
    if "could not translate host name" in detail or "name or service not known" in detail:
        return "database-host-not-found"
    if "connection refused" in detail:
        return "database-connection-refused"
    if "timeout" in detail or "timed out" in detail:
        return "database-connection-timeout"
    if "ssl" in detail or "certificate" in detail:
        return "database-ssl-error"
    if "does not exist" in detail:
        return "database-not-found"
    if "read-only" in detail or "readonly" in detail:
        return "database-read-only"
    return "database-operational-error"


@app.exception_handler(AppError)
async def handle_app_error(request: Request, error):
    return json_response(error.status, {"error": error.message})


async def handle_value_error(request: Request, error):
    return json_response(422, {"error": f"Ma’lumot formati noto‘g‘ri: {error}"})


for exception_type in (ValueError, TypeError):
    app.add_exception_handler(exception_type, handle_value_error)


@app.exception_handler(Exception)
async def handle_server_error(request: Request, error):
    print(f"Server xatosi: {type(error).__name__}: {error}")
    return json_response(500, {"error": "Serverda kutilmagan xato yuz berdi"})


def client_ip(request: Request):
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")


def current_session(request: Request, required=True):
    token = request.cookies.get("forever_session")
    session = database.get_session(token)
    if required and not session:
        raise AppError(401, "Sessiya tugagan. Qaytadan kiring")
    return session


def require_csrf(request: Request, session):
    if not constant_time_equal(request.headers.get("X-CSRF-Token"), session["csrf"]):
        raise AppError(403, "CSRF token noto‘g‘ri yoki mavjud emas")


def require_admin(session):
    if session["user"]["role"] != "admin":
        raise AppError(403, "Bu amal faqat administrator uchun")


async def read_json(request: Request):
    length = int(request.headers.get("Content-Length", "0"))
    if length <= 0:
        raise AppError(400, "JSON ma’lumot yuborilmadi")
    if length > 1_000_000:
        raise AppError(413, "So‘rov hajmi juda katta")
    try:
        value = json.loads((await request.body()).decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise AppError(400, "JSON formati noto‘g‘ri")
    if not isinstance(value, (dict, list)):
        raise AppError(422, "JSON obyekt yoki ro‘yxat bo‘lishi kerak")
    return value


def query_values(request: Request):
    return {key: values[0] for key, values in parse_qs(request.url.query).items()}


def login_rate_allowed(ip):
    current = time.time()
    with rate_lock:
        attempts = [stamp for stamp in login_attempts.get(ip, []) if current - stamp < 300]
        login_attempts[ip] = attempts
        return len(attempts) < 10


def record_login_failure(ip):
    with rate_lock:
        login_attempts.setdefault(ip, []).append(time.time())


def reset_login_failures(ip):
    with rate_lock:
        login_attempts.pop(ip, None)


@app.get("/api/health")
def health():
    backend = "postgres" if database.postgres else "sqlite"
    if startup_error:
        return json_response(503, {"status": "error", "database": "initialization_failed", "backend": backend, "errorType": type(startup_error).__name__, "errorCode": database_error_code(startup_error)})
    try:
        with database.connect() as connection:
            connection.execute("SELECT 1").fetchone()
    except Exception as error:
        return json_response(503, {"status": "error", "database": "unavailable", "backend": backend, "errorType": type(error).__name__, "errorCode": database_error_code(error)})
    return json_response(200, {"status": "ok", "database": "connected", "environment": APP_ENV})


@app.get("/api/config")
def config():
    return json_response(200, {"environment": APP_ENV})


@app.post("/api/auth/login")
async def login(request: Request):
    ip = client_ip(request)
    if not login_rate_allowed(ip):
        raise AppError(429, "Juda ko‘p urinish. 5 daqiqadan keyin qayta urinib ko‘ring")
    data = await read_json(request)
    user = database.user_by_email(data.get("email"))
    if not user or not verify_password(str(data.get("password", "")), user["password_hash"]):
        record_login_failure(ip)
        raise AppError(401, "Email yoki parol noto‘g‘ri")
    reset_login_failures(ip)
    device_id = request.headers.get("X-Device-ID", "")[:100]
    token, csrf = database.create_session(user["id"], device_id)
    cookie = session_cookie(token, SESSION_TTL_SECONDS, SESSION_COOKIE_SECURE)
    return json_response(200, {"user": database._account(user), "csrfToken": csrf, "deviceId": device_id}, {"Set-Cookie": cookie})


@app.post("/api/auth/verify-admin")
async def verify_admin_access(request: Request):
    session = current_session(request)
    if session["user"]["role"] == "admin":
        return json_response(200, {"ok": True})
    ip = client_ip(request)
    if not login_rate_allowed(ip):
        raise AppError(429, "Juda ko‘p urinish. 5 daqiqadan keyin qayta urinib ko‘ring")
    data = await read_json(request)
    admin = database.primary_admin()
    if not admin or not constant_time_equal(data.get("email"), admin["email"]) or not verify_password(str(data.get("password", "")), admin["password_hash"]):
        record_login_failure(ip)
        raise AppError(401, "Administrator email yoki paroli noto‘g‘ri")
    reset_login_failures(ip)
    return json_response(200, {"ok": True})


@app.post("/api/ai/chat")
async def ai_chat(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    data = await read_json(request)
    message = str(data.get("message", "")).strip()
    if not message:
        raise AppError(422, "Savol matni bo‘sh")
    if len(message) > 1000:
        raise AppError(422, "Savol 1000 belgidan oshmasligi kerak")
    return json_response(200, {"reply": assistant_answer(database, session["user"], message)})


@app.post("/api/integrations/sheets")
async def sheets_webhook(request: Request):
    admin = database.primary_admin()
    if not admin:
        raise AppError(500, "Webhook administratori topilmadi")
    if WEBHOOK_SECRET:
        if not constant_time_equal(request.headers.get("X-Webhook-Secret"), WEBHOOK_SECRET):
            raise AppError(401, "Webhook kaliti noto‘g‘ri")
    elif not constant_time_equal(request.headers.get("X-Admin-Email"), admin["email"]) or not verify_password(request.headers.get("X-Admin-Password"), admin["password_hash"]):
        raise AppError(401, "Webhook administrator login ma’lumotlari noto‘g‘ri")
    payload = await read_json(request)
    rows = payload if isinstance(payload, list) else payload.get("rows", [])
    check_phone = payload.get("checkPhone", True) if isinstance(payload, dict) else True
    if not isinstance(rows, list) or not rows:
        raise AppError(422, "rows ro‘yxati bo‘sh bo‘lmasligi kerak")
    if len(rows) > 500:
        raise AppError(422, "Bir so‘rovda eng ko‘pi 500 qator yuborish mumkin")
    return json_response(200, database.import_sheet_rows(rows, admin, check_phone=check_phone))


@app.get("/api/integrations/sheets/status")
def sheets_sync_status(request: Request):
    current_session(request)
    return json_response(200, all_sync_status(database))


@app.post("/api/integrations/sheets/sync")
def sheets_sync_now(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    force = request.query_params.get("force") == "1"
    return json_response(200, sync_all_lead_sheets(database, force=force))


@app.get("/api/auth/me")
def auth_me(request: Request):
    session = current_session(request)
    return json_response(200, {"user": session["account"], "csrfToken": session["csrf"], "deviceId": session["deviceId"]})


@app.post("/api/auth/change-password")
async def change_password(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    data = await read_json(request)
    database.change_password(session["user"], data.get("currentPassword"), data.get("newPassword"))
    return json_response(200, {"ok": True}, {"Set-Cookie": clear_session_cookie(SESSION_COOKIE_SECURE)})


@app.post("/api/auth/logout")
def logout(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    database.delete_session(request.cookies.get("forever_session"))
    return json_response(200, {"ok": True}, {"Set-Cookie": clear_session_cookie(SESSION_COOKIE_SECURE)})


@app.get("/api/bootstrap")
def bootstrap(request: Request):
    session = current_session(request)
    data = database.bootstrap(session["user"])
    data.update({"user": session["account"], "csrfToken": session["csrf"]})
    return json_response(200, data)


@app.get("/api/admin/student-purge-status")
def student_purge_status(request: Request):
    session = current_session(request)
    require_admin(session)
    return json_response(200, purge_status(database))


@app.get("/api/students")
def active_students(request: Request):
    raise AppError(404, "Student bo‘limi o‘chirilgan")


@app.post(f"{STUDENT_API_PATH}/{{student_id}}/files")
async def upload_student_document(request: Request, student_id: int):
    session = current_session(request)
    require_csrf(request, session)
    length = int(request.headers.get("Content-Length", "0"))
    if length > MAX_FILE_SIZE:
        raise AppError(413, "Fayl hajmi 10 MB dan oshmasligi kerak")
    content = await request.body()
    application_id = request.query_params.get("applicationId")
    result = await upload_student_file(
        database, session, student_id,
        request.query_params.get("filename", "document"), content,
        request.headers.get("Content-Type", "application/octet-stream"),
        request.query_params.get("category", "document"),
        int(application_id) if application_id else None,
    )
    return json_response(201, result)


@app.get("/api/student-files/{file_id}")
async def download_student_document(request: Request, file_id: int):
    session = current_session(request)
    content, metadata = await download_student_file(database, session, file_id)
    filename = metadata["originalName"].encode("ascii", "ignore").decode() or "document"
    return Response(content, media_type=metadata["mimeType"], headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })


@app.api_route(STUDENT_API_PATH, methods=["GET", "POST"])
@app.api_route(f"{STUDENT_API_PATH}/{{path:path}}", methods=["GET", "POST", "PATCH", "PUT"])
async def student_records(request: Request, path: str = ""):
    session = current_session(request)
    if request.method != "GET":
        require_csrf(request, session)
    data = await read_json(request) if request.method in ("POST", "PATCH", "PUT") else None
    if not path or path == "student-records":
        api_path = STUDENT_API_PATH
    elif path.startswith(STUDENT_API_PATH):
        api_path = path
    else:
        api_path = f"{STUDENT_API_PATH}/{path}"
    status, payload = dispatch_student_api(database, session, request.method, api_path, parse_qs(request.url.query), data)
    return json_response(status, payload)


@app.get("/api/leads")
def list_leads(request: Request):
    session = current_session(request)
    return json_response(200, {"items": database.list_leads(session["user"], query_values(request))})


@app.post("/api/leads")
async def create_lead(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    return json_response(201, database.create_lead(session["user"], await read_json(request)))


@app.get("/api/leads/{lead_id}")
def get_lead(request: Request, lead_id: int):
    session = current_session(request)
    with database.connect() as connection:
        return json_response(200, database._get_lead(connection, session["user"], lead_id))


@app.put("/api/leads/{lead_id}")
async def update_lead(request: Request, lead_id: int):
    session = current_session(request)
    require_csrf(request, session)
    return json_response(200, database.update_lead(session["user"], lead_id, await read_json(request)))


@app.delete("/api/leads/{lead_id}")
def delete_lead(request: Request, lead_id: int):
    session = current_session(request)
    require_csrf(request, session)
    require_admin(session)
    database.delete_lead(session["user"], lead_id)
    return json_response(200, {"ok": True})


@app.get("/api/reminders")
def reminders(request: Request):
    session = current_session(request)
    return json_response(200, {"items": database.due_reminders(session["user"])})


@app.post("/api/reminders/{lead_id}/ack")
def acknowledge_reminder(request: Request, lead_id: int):
    session = current_session(request)
    require_csrf(request, session)
    database.acknowledge_reminder(session["user"], lead_id)
    return json_response(200, {"ok": True})


@app.post("/api/operators")
async def create_operator(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    require_admin(session)
    return json_response(201, database.create_operator(await read_json(request)))


@app.patch("/api/operators/{operator_id}")
async def update_operator(request: Request, operator_id: int):
    session = current_session(request)
    require_csrf(request, session)
    require_admin(session)
    return json_response(200, database.update_operator(operator_id, await read_json(request)))


@app.post("/api/admin/import-sqlite")
async def import_sqlite(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    require_admin(session)
    return json_response(200, database.import_legacy_snapshot(await read_json(request)))


@app.put("/api/settings")
async def update_settings(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    require_admin(session)
    database.update_settings(await read_json(request))
    return json_response(200, database.get_settings())


@app.get("/api/reports")
def report(request: Request):
    session = current_session(request)
    query = parse_qs(request.url.query)
    data = database.report(session["user"], query.get("period", ["weekly"])[0], query.get("anchor", [None])[0])
    return json_response(200, data)


@app.post("/api/demo/purge")
def purge_demo(request: Request):
    session = current_session(request)
    require_csrf(request, session)
    require_admin(session)
    database.purge_demo_leads(session["user"])
    return json_response(200, {"ok": True})


def report_csv(user, period, anchor=None):
    return build_report_csv(database.report(user, period, anchor))


def leads_csv(user, query):
    items = database.list_leads(user, query)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Ism-sharif", "Telefon", "Manba", "Xizmat", "Status", "Operator", "Izoh", "Yaratilgan sana"])
    for lead in items:
        writer.writerow([f"LD-{lead['id']}", lead["name"], lead["phone"], lead["source"], lead["service"], lead["stage"], lead["owner"], lead["note"], lead["createdAt"]])
    return output.getvalue()


@app.get("/api/export.csv")
def export_csv(request: Request):
    session = current_session(request)
    query = parse_qs(request.url.query)
    period = query.get("period", [None])[0]
    if period:
        content = report_csv(session["user"], period, query.get("anchor", [None])[0])
        filename = f"forever-crm-{period}-report.csv"
    else:
        content = leads_csv(session["user"], query_values(request))
        filename = "forever-crm-leads.csv"
    return Response(
        ("\ufeff" + content).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"}
    )


def static_response(file_path):
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
        content_type += "; charset=utf-8"
    return FileResponse(file_path, media_type=content_type, headers={"Cache-Control": "no-cache"})


@app.api_route("/", methods=["GET", "HEAD"])
def index():
    return static_response(Path(BASE_DIR, "index.html"))


@app.api_route("/{file_name}", methods=["GET", "HEAD"])
def static_file(file_name: str):
    if file_name not in STATIC_FILES:
        raise AppError(404, "Sahifa topilmadi")
    file_path = Path(BASE_DIR, file_name).resolve()
    if BASE_DIR not in file_path.parents or not file_path.is_file():
        raise AppError(404, "Sahifa topilmadi")
    return static_response(file_path)
