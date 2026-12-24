import csv
import io
import json
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .assistant import answer as assistant_answer
from .config import APP_ENV, BASE_DIR, SESSION_COOKIE_SECURE, SESSION_TTL_SECONDS, WEBHOOK_SECRET
from .database import AppError, Database
from .exports import report_csv as build_report_csv
from .security import clear_session_cookie, constant_time_equal, parse_cookies, session_cookie, verify_password
from .student_purge import purge_status
from .sheets_sync import all_sync_status, sync_all_lead_sheets
from .student_api import BASE_PATH as STUDENT_API_PATH, dispatch_student_api
from .student_files import MAX_FILE_SIZE, download_student_file_sync, upload_student_file

STATIC_FILES = {"index.html", "styles.css", "theme.css", "theme.js", "app.js",  "auth.js", "api.js", "favicon.svg", "forever-study.png", "favicon.png", "favicon.ico", "manifest.webmanifest", "sw.js", "offline.html", "pwa-192.png", "pwa-512.png"}


class CRMHandler(BaseHTTPRequestHandler):
    database = None
    login_attempts = {}
    rate_lock = threading.Lock()

    def client_ip(self):
        forwarded = self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        return forwarded or (self.client_address[0] if self.client_address else "unknown")

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {self.client_ip()} {format % args}")

    def security_headers(self):
        return {
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: https://images.unsplash.com; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        }

    def send_bytes(self, status, content, content_type, extra=None):
        self.send_response(status)
        for key, value in self.security_headers().items():
            self.send_header(key, value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def send_json(self, status, data, extra=None):
        headers = {"Cache-Control": "no-store", **(extra or {})}
        self.send_bytes(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", headers)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            raise AppError(400, "JSON ma’lumot yuborilmadi")
        if length > 1_000_000:
            raise AppError(413, "So‘rov hajmi juda katta")
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise AppError(400, "JSON formati noto‘g‘ri")
        if not isinstance(value, (dict, list)):
            raise AppError(422, "JSON obyekt yoki ro‘yxat bo‘lishi kerak")
        return value

    def session(self, required=True):
        token = parse_cookies(self.headers.get("Cookie")).get("forever_session")
        session = self.database.get_session(token)
        if required and not session:
            raise AppError(401, "Sessiya tugagan. Qaytadan kiring")
        return session

    def require_csrf(self, session):
        if not constant_time_equal(self.headers.get("X-CSRF-Token"), session["csrf"]):
            raise AppError(403, "CSRF token noto‘g‘ri yoki mavjud emas")

    def require_admin(self, session):
        if session["user"]["role"] != "admin":
            raise AppError(403, "Bu amal faqat administrator uchun")

    def login_rate_allowed(self, ip):
        current = time.time()
        with self.rate_lock:
            attempts = [stamp for stamp in self.login_attempts.get(ip, []) if current - stamp < 300]
            self.login_attempts[ip] = attempts
            return len(attempts) < 10

    def record_login_failure(self, ip):
        with self.rate_lock:
            self.login_attempts.setdefault(ip, []).append(time.time())

    def reset_login_failures(self, ip):
        with self.rate_lock:
            self.login_attempts.pop(ip, None)

    def do_GET(self): self.handle_request()
    def do_HEAD(self): self.handle_request()
    def do_POST(self): self.handle_request()
    def do_PUT(self): self.handle_request()
    def do_PATCH(self): self.handle_request()
    def do_DELETE(self): self.handle_request()

    def handle_request(self):
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            if not path.startswith("/api/"):
                return self.serve_static(path)
            if path == "/api/health" and self.command == "GET":
                with self.database.connect() as connection:
                    connection.execute("SELECT 1").fetchone()
                return self.send_json(200, {"status": "ok", "database": "connected", "environment": APP_ENV})
            if path == "/api/config" and self.command == "GET":
                return self.send_json(200, {"environment": APP_ENV})
            if path == "/api/auth/login" and self.command == "POST":
                return self.login()
            if path == "/api/integrations/sheets" and self.command == "POST":
                return self.sheets_webhook()
            session = self.session()
            if path == "/api/auth/verify-admin" and self.command == "POST":
                return self.verify_admin_access(session)
            if path == "/api/ai/chat" and self.command == "POST":
                self.require_csrf(session)
                data = self.read_json()
                message = str(data.get("message", "")).strip()
                if not message:
                    raise AppError(422, "Savol matni bo‘sh")
                if len(message) > 1000:
                    raise AppError(422, "Savol 1000 belgidan oshmasligi kerak")
                return self.send_json(200, {"reply": assistant_answer(self.database, session["user"], message)})
            if path == "/api/integrations/sheets/status" and self.command == "GET":
                return self.send_json(200, all_sync_status(self.database))
            if path == "/api/integrations/sheets/sync" and self.command == "POST":
                self.require_csrf(session)
                query = parse_qs(parsed.query)
                return self.send_json(200, sync_all_lead_sheets(self.database, force=query.get("force") == ["1"]))
            if path == "/api/auth/me" and self.command == "GET":
                return self.send_json(200, {"user": session["account"], "csrfToken": session["csrf"], "deviceId": session["deviceId"]})
            if path == "/api/auth/change-password" and self.command == "POST":
                self.require_csrf(session)
                data = self.read_json()
                self.database.change_password(session["user"], data.get("currentPassword"), data.get("newPassword"))
                return self.send_json(200, {"ok": True}, {"Set-Cookie": clear_session_cookie(SESSION_COOKIE_SECURE)})
            if path == "/api/auth/logout" and self.command == "POST":
                self.require_csrf(session)
                token = parse_cookies(self.headers.get("Cookie")).get("forever_session")
                self.database.delete_session(token)
                return self.send_json(200, {"ok": True}, {"Set-Cookie": clear_session_cookie(SESSION_COOKIE_SECURE)})
            if path == "/api/bootstrap" and self.command == "GET":
                data = self.database.bootstrap(session["user"])
                data.update({"user": session["account"], "csrfToken": session["csrf"]})
                return self.send_json(200, data)
            if path == "/api/admin/student-purge-status" and self.command == "GET":
                self.require_admin(session)
                return self.send_json(200, purge_status(self.database))
            if path == "/api/students" and self.command == "GET":
                raise AppError(404, "Student bo‘limi o‘chirilgan")
            if path.startswith("/api/student-files/") and self.command == "GET":
                file_id = int(path.rsplit("/", 1)[-1])
                content, metadata = download_student_file_sync(self.database, session, file_id)
                filename = metadata["originalName"].encode("ascii", "ignore").decode() or "document"
                return self.send_bytes(200, content, metadata["mimeType"], {
                    "Content-Disposition": f'attachment; filename="{filename}"',
                    "Cache-Control": "private, no-store",
                })
            if path.startswith(STUDENT_API_PATH) and path.endswith("/files") and self.command == "POST":
                import asyncio

                self.require_csrf(session)
                length = int(self.headers.get("Content-Length", "0"))
                if length > MAX_FILE_SIZE:
                    raise AppError(413, "Fayl hajmi 10 MB dan oshmasligi kerak")
                segments = path.strip("/").split("/")
                if len(segments) != 4 or not segments[2].isdigit():
                    raise AppError(404, "Student API manzili topilmadi")
                query = parse_qs(parsed.query)
                application_id = query.get("applicationId", [None])[0]
                result = asyncio.run(upload_student_file(
                    self.database, session, int(segments[2]), query.get("filename", ["document"])[0],
                    self.rfile.read(length), self.headers.get("Content-Type", "application/octet-stream"),
                    query.get("category", ["document"])[0], int(application_id) if application_id else None,
                ))
                return self.send_json(201, result)
            if path.startswith(STUDENT_API_PATH):
                if self.command in ("POST", "PATCH", "PUT"):
                    self.require_csrf(session)
                data = self.read_json() if self.command in ("POST", "PATCH", "PUT") else None
                status, payload = dispatch_student_api(self.database, session, self.command, path, parse_qs(parsed.query), data)
                return self.send_json(status, payload)
            if path == "/api/leads" and self.command == "GET":
                filters = {key: values[0] for key, values in parse_qs(parsed.query).items()}
                return self.send_json(200, {"items": self.database.list_leads(session["user"], filters)})
            if path == "/api/leads" and self.command == "POST":
                self.require_csrf(session)
                return self.send_json(201, self.database.create_lead(session["user"], self.read_json()))
            if path.startswith("/api/leads/"):
                path_parts = path.split("/")
                if self.command == "PATCH" and len(path_parts) == 6 and path_parts[4] == "history":
                    self.require_csrf(session)
                    self.require_admin(session)
                    data = self.read_json()
                    return self.send_json(200, self.database.update_lead_history(session["user"], int(path_parts[3]), int(path_parts[5]), data.get("title"), data.get("text")))
                lead_id = int(path.rsplit("/", 1)[-1])
                if self.command == "GET":
                    with self.database.connect() as connection:
                        return self.send_json(200, self.database._get_lead(connection, session["user"], lead_id))
                if self.command == "PUT":
                    self.require_csrf(session)
                    return self.send_json(200, self.database.update_lead(session["user"], lead_id, self.read_json()))
                if self.command == "DELETE":
                    self.require_csrf(session)
                    self.require_admin(session)
                    self.database.delete_lead(session["user"], lead_id)
                    return self.send_json(200, {"ok": True})
            if path == "/api/reminders" and self.command == "GET":
                return self.send_json(200, {"items": self.database.due_reminders(session["user"])})
            if path.startswith("/api/reminders/") and path.endswith("/ack") and self.command == "POST":
                self.require_csrf(session)
                lead_id = int(path.split("/")[-2])
                self.database.acknowledge_reminder(session["user"], lead_id)
                return self.send_json(200, {"ok": True})
            if path == "/api/operators" and self.command == "POST":
                self.require_csrf(session)
                self.require_admin(session)
                return self.send_json(201, self.database.create_operator(self.read_json()))
            if path.startswith("/api/operators/") and self.command == "PATCH":
                self.require_csrf(session)
                self.require_admin(session)
                operator_id = int(path.rsplit("/", 1)[-1])
                return self.send_json(200, self.database.update_operator(operator_id, self.read_json()))
            if path == "/api/settings" and self.command == "PUT":
                self.require_csrf(session)
                self.require_admin(session)
                self.database.update_settings(self.read_json())
                return self.send_json(200, self.database.get_settings())
            if path == "/api/reports" and self.command == "GET":
                query = parse_qs(parsed.query)
                return self.send_json(200, self.database.report(session["user"], query.get("period", ["weekly"])[0], query.get("anchor", [None])[0]))
            if path == "/api/demo/purge" and self.command == "POST":
                self.require_csrf(session)
                self.require_admin(session)
                self.database.purge_demo_leads(session["user"])
                return self.send_json(200, {"ok": True})
            if path == "/api/export.csv" and self.command == "GET":
                query = parse_qs(parsed.query)
                if "period" in query:
                    return self.export_report_csv(session["user"], query["period"][0], query.get("anchor", [None])[0])
                return self.export_csv(session["user"], query)
            raise AppError(404, "API manzili topilmadi")
        except AppError as error:
            self.send_json(error.status, {"error": error.message})
        except (ValueError, TypeError) as error:
            self.send_json(422, {"error": f"Ma’lumot formati noto‘g‘ri: {error}"})
        except Exception as error:
            print(f"Server xatosi: {type(error).__name__}: {error}")
            self.send_json(500, {"error": "Serverda kutilmagan xato yuz berdi"})

    def login(self):
        ip = self.client_ip()
        if not self.login_rate_allowed(ip):
            raise AppError(429, "Juda ko‘p urinish. 5 daqiqadan keyin qayta urinib ko‘ring")
        data = self.read_json()
        user = self.database.user_by_email(data.get("email"))
        if not user or not verify_password(str(data.get("password", "")), user["password_hash"]):
            self.record_login_failure(ip)
            raise AppError(401, "Email yoki parol noto‘g‘ri")
        self.reset_login_failures(ip)
        device_id = self.headers.get("X-Device-ID", "")[:100]
        token, csrf = self.database.create_session(user["id"], device_id)
        return self.send_json(200, {"user": self.database._account(user), "csrfToken": csrf, "deviceId": device_id}, {"Set-Cookie": session_cookie(token, SESSION_TTL_SECONDS, SESSION_COOKIE_SECURE)})

    def verify_admin_access(self, session):
        if session["user"]["role"] == "admin":
            return self.send_json(200, {"ok": True})
        ip = self.client_ip()
        if not self.login_rate_allowed(ip):
            raise AppError(429, "Juda ko‘p urinish. 5 daqiqadan keyin qayta urinib ko‘ring")
        data = self.read_json()
        admin = self.database.primary_admin()
        if not admin or not constant_time_equal(data.get("email"), admin["email"]) or not verify_password(str(data.get("password", "")), admin["password_hash"]):
            self.record_login_failure(ip)
            raise AppError(401, "Administrator email yoki paroli noto‘g‘ri")
        self.reset_login_failures(ip)
        return self.send_json(200, {"ok": True})

    def sheets_webhook(self):
        admin = self.database.primary_admin()
        if not admin:
            raise AppError(500, "Webhook administratori topilmadi")
        if WEBHOOK_SECRET:
            if not constant_time_equal(self.headers.get("X-Webhook-Secret"), WEBHOOK_SECRET):
                raise AppError(401, "Webhook kaliti noto‘g‘ri")
        elif not constant_time_equal(self.headers.get("X-Admin-Email"), admin["email"]) or not verify_password(self.headers.get("X-Admin-Password"), admin["password_hash"]):
            raise AppError(401, "Webhook administrator login ma’lumotlari noto‘g‘ri")
        payload = self.read_json()
        rows = payload if isinstance(payload, list) else payload.get("rows", [])
        if not isinstance(rows, list) or not rows:
            raise AppError(422, "rows ro‘yxati bo‘sh bo‘lmasligi kerak")
        if len(rows) > 500:
            raise AppError(422, "Bir so‘rovda eng ko‘pi 500 qator yuborish mumkin")
        return self.send_json(200, self.database.import_sheet_rows(rows, admin))

    def export_report_csv(self, user, period, anchor=None):
        content = ("\ufeff" + build_report_csv(self.database.report(user, period, anchor))).encode("utf-8")
        self.send_bytes(200, content, "text/csv; charset=utf-8", {"Content-Disposition": f'attachment; filename="forever-crm-{period}-report.csv"', "Cache-Control": "no-store"})

    def export_csv(self, user, query):
        filters = {key: values[0] for key, values in query.items()}
        items = self.database.list_leads(user, filters)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Ism-sharif", "Telefon", "Manba", "Xizmat", "Status", "Operator", "Izoh", "Yaratilgan sana"])
        for lead in items:
            writer.writerow([f"LD-{lead['id']}", lead["name"], lead["phone"], lead["source"], lead["service"], lead["stage"], lead["owner"], lead["note"], lead["createdAt"]])
        content = ("\ufeff" + output.getvalue()).encode("utf-8")
        self.send_bytes(200, content, "text/csv; charset=utf-8", {"Content-Disposition": 'attachment; filename="forever-crm-leads.csv"', "Cache-Control": "no-store"})

    def serve_static(self, path):
        name = unquote(path).lstrip("/") or "index.html"
        if name not in STATIC_FILES:
            return self.send_json(404, {"error": "Sahifa topilmadi"})
        file_path = Path(BASE_DIR, name).resolve()
        if BASE_DIR not in file_path.parents or not file_path.is_file():
            return self.send_json(404, {"error": "Sahifa topilmadi"})
        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
            content_type += "; charset=utf-8"
        self.send_bytes(200, file_path.read_bytes(), content_type, {"Cache-Control": "no-cache"})


def create_server(host, port):
    database = Database()
    database.initialize()
    CRMHandler.database = database
    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer((host, port), CRMHandler)
