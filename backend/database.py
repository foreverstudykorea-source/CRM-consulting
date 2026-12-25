import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from .config import ADMIN_CREDENTIALS_VERSION, ADMIN_EMAIL, ADMIN_PASSWORD, APP_TIMEZONE, DATABASE_PATH, DATABASE_URL, SESSION_TTL_SECONDS
from .security import hash_password, new_token, token_hash, utc_timestamp, verify_password

STAGES = {"yangi", "kotarmadi", "band", "qiziqdi", "oylab-koradi", "meeting", "qayta-aloqa", "shartnoma", "shartnoma-qildi", "kuzga", "kerak-emas", "sifatsiz"}
SOURCES = {"Instagram", "Telegram", "Sayt", "Facebook"}
INTENTS = {"work-travel", "korea-education", "korean-language", "consulting"}
COLORS = ["avatar-blue", "avatar-green", "avatar-purple", "avatar-amber", "avatar-red", "avatar-cyan", "avatar-gray"]
RECOVERY_ADMIN_EMAIL = "+998994700888"
RECOVERY_ADMIN_PASSWORD_HASH = "pbkdf2_sha256$240000$17636481c3ab608415a88a03b1c4c540$6ca2321a85b377f5d70a49dfa1b97b825fa70dc2c8c5c071c3a44ebad3d355c8"
RECOVERY_ADMIN_VERSION = "phone-admin-2026-12-13-v1"
LEGACY_COLUMNS = {
    "users": ["id", "name", "email", "password_hash", "role", "job_title", "phone", "color", "online", "active", "created_at"],
    "leads": ["id", "external_id", "name", "phone", "phone_normalized", "source", "service", "stage", "owner_id", "created_by", "note", "color", "version", "created_at", "updated_at", "contracted_at", "ad_id", "ad_name", "adset_id", "adset_name", "campaign_id", "campaign_name", "form_id", "form_name", "platform", "is_organic", "ad_url", "intent"],
    "follow_ups": ["id", "lead_id", "scheduled_at", "note", "done", "reminded_at", "completed_at", "created_by", "created_at"],
    "activities": ["id", "lead_id", "actor_id", "title", "text", "created_at"],
    "settings": ["key", "value"]
}


def classify_intent(data):
    if isinstance(data, sqlite3.Row):
        data = dict(data)
    text = " ".join(str(data.get(key, "") or "") for key in ["service", "form_name", "ad_name", "campaign_name", "note"]).lower()
    normalized = text.replace("_", " ").replace("-", " ")
    if any(term in normalized for term in ["work and travel", "work & travel", "workandtravel", "work travel", "germany", "german", "nemis", "deutschland"]):
        return "work-travel"
    if any(term in normalized for term in ["koreys tili", "korean language", "til kursi", "topik", "korean course", "koreyscha"]):
        return "korean-language"
    if any(term in normalized for term in ["koreya", "korea", "koreyada", "magistr", "bakalavr", "grant", "universitet", "kasbiy ta'lim", "kasbiy talim"]):
        return "korea-education"
    return "korea-education"


class AppError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def local_datetime(date, time):
    try:
        value = datetime.fromisoformat(f"{date}T{time}")
        if not date or not time:
            raise ValueError
        return value.replace(tzinfo=APP_TIMEZONE).astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        raise AppError(422, "Sana yoki vaqt formati noto‘g‘ri")


def local_parts(value):
    local = datetime.fromisoformat(value).astimezone(APP_TIMEZONE)
    return local.date().isoformat(), local.strftime("%H:%M")


def external_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=APP_TIMEZONE)
        return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        return None


def required_text(value, field, maximum):
    text = str(value or "").strip()
    if not text:
        raise AppError(422, f"{field} majburiy")
    if len(text) > maximum:
        raise AppError(422, f"{field} {maximum} belgidan oshmasligi kerak")
    return text


class Database:
    def __init__(self, path=DATABASE_PATH, database_url=DATABASE_URL):
        self.path = str(path)
        self.database_url = database_url
        self.postgres = bool(database_url)

    def connect(self):
        if self.postgres:
            from .postgres import PostgresConnection
            return PostgresConnection(self.database_url)
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def initialize(self):
        with self.connect() as connection:
            schema = """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin','employee')),
                    job_title TEXT NOT NULL DEFAULT 'Operator',
                    phone TEXT NOT NULL DEFAULT '',
                    color TEXT NOT NULL DEFAULT 'avatar-blue',
                    online INTEGER NOT NULL DEFAULT 1,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    token_hash TEXT NOT NULL UNIQUE,
                    csrf_token TEXT NOT NULL,
                    device_id TEXT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    external_id TEXT UNIQUE,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    phone_normalized TEXT NOT NULL,
                    source TEXT NOT NULL,
                    service TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    note TEXT NOT NULL DEFAULT '',
                    color TEXT NOT NULL DEFAULT 'avatar-blue',
                    version INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS follow_ups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lead_id INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
                    scheduled_at TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    done INTEGER NOT NULL DEFAULT 0,
                    reminded_at TEXT,
                    completed_at TEXT,
                    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lead_id INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
                    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    title TEXT NOT NULL,
                    text TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_leads_owner ON leads(owner_id);
                CREATE INDEX IF NOT EXISTS idx_leads_stage ON leads(stage);
                CREATE INDEX IF NOT EXISTS idx_leads_source ON leads(source);
                CREATE INDEX IF NOT EXISTS idx_leads_created ON leads(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_leads_phone ON leads(phone_normalized);
                CREATE INDEX IF NOT EXISTS idx_followups_schedule ON follow_ups(done, reminded_at, scheduled_at);
                CREATE INDEX IF NOT EXISTS idx_activities_lead ON activities(lead_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
            """
            if self.postgres:
                schema = schema.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY").replace("UNIQUE COLLATE NOCASE", "UNIQUE")
                connection.execute(schema)
                connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON users(LOWER(email))")
                lead_columns = {row["name"] for row in connection.execute("SELECT column_name AS name FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'leads'").fetchall()}
            else:
                connection.executescript(schema)
                lead_columns = {row["name"] for row in connection.execute("PRAGMA table_info(leads)").fetchall()}
            session_columns = {row["name"] for row in connection.execute("SELECT column_name AS name FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'sessions'").fetchall()} if self.postgres else {row["name"] for row in connection.execute("PRAGMA table_info(sessions)").fetchall()}
            if "device_id" not in session_columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN device_id TEXT")
            if "contracted_at" not in lead_columns:
                connection.execute("ALTER TABLE leads ADD COLUMN contracted_at TEXT")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_leads_contracted ON leads(contracted_at)")
            connection.execute("UPDATE leads SET contracted_at = created_at WHERE stage = 'shartnoma-qildi' AND contracted_at IS NULL")
            metadata_columns = {"ad_id": "TEXT", "ad_name": "TEXT", "adset_id": "TEXT", "adset_name": "TEXT", "campaign_id": "TEXT", "campaign_name": "TEXT", "form_id": "TEXT", "form_name": "TEXT", "platform": "TEXT", "is_organic": "INTEGER", "ad_url": "TEXT", "intent": "TEXT NOT NULL DEFAULT 'consulting'"}
            for column, definition in metadata_columns.items():
                if column not in lead_columns:
                    connection.execute(f"ALTER TABLE leads ADD COLUMN {column} {definition}")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_leads_intent ON leads(intent)")
            for row in connection.execute("SELECT id,service,note,ad_name,campaign_name,form_name FROM leads WHERE intent IS NULL OR intent = '' OR intent = 'consulting'").fetchall():
                connection.execute("UPDATE leads SET intent = ? WHERE id = ?", (classify_intent(row), row["id"]))
            user_count = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if user_count == 0:
                if len(ADMIN_PASSWORD) < 10:
                    raise RuntimeError("Production uchun kamida 10 belgili ADMIN_PASSWORD kerak")
                self._insert_user(connection, "Abu Abdurrohman", ADMIN_EMAIL, ADMIN_PASSWORD, "admin", "Asosiy administrator", "+998994700888", "avatar-navy")
            defaults = {
                "company": "Forever Study Consulting", "admin": "Azizbek Aliyev", "email": "info@foreverstudy.uz",
                "phone": "+998 71 200 00 00", "address": "Toshkent shahri, Mirzo Ulug‘bek tumani",
                "notifications": json.dumps({"newLead": True, "callback": True, "dailyReport": False})
            }
            for key, value in defaults.items():
                statement = "INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT DO NOTHING" if self.postgres else "INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)"
                connection.execute(statement, (key, value))
            if ADMIN_CREDENTIALS_VERSION:
                stored_version = connection.execute("SELECT value FROM settings WHERE key = 'admin_credentials_version'").fetchone()
                if not stored_version or stored_version["value"] != ADMIN_CREDENTIALS_VERSION:
                    if len(ADMIN_PASSWORD) < 10:
                        raise RuntimeError("Administrator paroli kamida 10 belgidan iborat bo‘lishi kerak")
                    admin = connection.execute("SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1").fetchone()
                    if admin:
                        connection.execute("UPDATE users SET email = ?, password_hash = ? WHERE id = ?", (ADMIN_EMAIL, hash_password(ADMIN_PASSWORD), admin["id"]))
                        connection.execute("DELETE FROM sessions WHERE user_id = ?", (admin["id"],))
                    else:
                        self._insert_user(connection, "Abu Abdurrohman", ADMIN_EMAIL, ADMIN_PASSWORD, "admin", "Asosiy administrator", "+998994700888", "avatar-navy")
                    connection.execute("INSERT INTO settings(key,value) VALUES ('admin_credentials_version',?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (ADMIN_CREDENTIALS_VERSION,))
            recovery_version = connection.execute("SELECT value FROM settings WHERE key = 'recovery_admin_version'").fetchone()
            if not recovery_version or recovery_version["value"] != RECOVERY_ADMIN_VERSION:
                admin = connection.execute("SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1").fetchone()
                if admin:
                    connection.execute("UPDATE users SET email = ?, password_hash = ? WHERE id = ?", (RECOVERY_ADMIN_EMAIL, RECOVERY_ADMIN_PASSWORD_HASH, admin["id"]))
                    connection.execute("DELETE FROM sessions WHERE user_id = ?", (admin["id"],))
                else:
                    connection.execute("INSERT INTO users(name,email,password_hash,role,job_title,phone,color,created_at) VALUES (?,?,?,?,?,?,?,?)", ("Abu Abdurrohman", RECOVERY_ADMIN_EMAIL, RECOVERY_ADMIN_PASSWORD_HASH, "admin", "Asosiy administrator", RECOVERY_ADMIN_EMAIL, "avatar-navy", utc_now()))
                connection.execute("INSERT INTO settings(key,value) VALUES ('recovery_admin_version',?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (RECOVERY_ADMIN_VERSION,))
            connection.execute("DELETE FROM sessions WHERE expires_at < ?", (utc_timestamp(),))
        from .student_schema import apply_student_schema
        apply_student_schema(self)
        from .student_purge import purge_student_data
        try:
            purge_student_data(self)
        except Exception as error:
            with self.connect() as connection:
                connection.execute("INSERT INTO settings(key,value) VALUES ('student_data_purge_error',?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (type(error).__name__,))

    def _insert_user(self, connection, name, email, password, role, job_title, phone, color):
        statement = "INSERT INTO users(name,email,password_hash,role,job_title,phone,color,created_at) VALUES (?,?,?,?,?,?,?,?)"
        if self.postgres:
            return connection.execute(statement + " RETURNING id", (name, email.lower(), hash_password(password), role, job_title, phone, color, utc_now())).fetchone()["id"]
        cursor = connection.execute(statement, (name, email.lower(), hash_password(password), role, job_title, phone, color, utc_now()))
        return cursor.lastrowid

    def _phone(self, phone):
        text = str(phone or "").strip()
        normalized = "".join(character for character in text if character.isdigit())
        if normalized:
            return normalized
        match = re.search(r"@([A-Za-z][A-Za-z0-9_]{2,31})|t\.me/([A-Za-z][A-Za-z0-9_]{2,31})|(?:tgdan|telegram)\s+([A-Za-z][A-Za-z0-9_]{2,31})", text, re.IGNORECASE)
        if match:
            return "@" + next(value for value in match.groups() if value).lower()
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,31}", text):
            return f"@{text.lower()}"
        raise AppError(422, "Telefon raqam yoki Telegram username kiriting")

    def _account(self, row):
        admin = row["role"] == "admin"
        return {"id": "admin" if admin else f"employee-{row['id']}", "userId": row["id"], "name": row["name"], "role": row["role"], "operatorId": None if admin else row["id"], "email": row["email"]}

    def _operator(self, row):
        return {"id": row["id"], "name": row["name"], "role": row["job_title"], "systemRole": row["role"], "phone": row["phone"], "email": row["email"], "online": bool(row["online"]), "color": row["color"]}

    def user_by_email(self, email):
        raw = str(email or "").strip().lower()
        digits = "".join(character for character in raw if character.isdigit())
        candidates = [raw]
        if len(digits) >= 9:
            candidates.extend([f"+{digits}", digits])
        placeholders = ",".join("?" for _ in candidates)
        with self.connect() as connection:
            return connection.execute(f"SELECT * FROM users WHERE email IN ({placeholders}) AND active = 1 LIMIT 1", candidates).fetchone()

    def user_by_id(self, user_id):
        with self.connect() as connection:
            return connection.execute("SELECT * FROM users WHERE id = ? AND active = 1", (int(user_id),)).fetchone()

    def primary_admin(self):
        with self.connect() as connection:
            return connection.execute("SELECT * FROM users WHERE role = 'admin' AND active = 1 ORDER BY id LIMIT 1").fetchone()

    def create_session(self, user_id, device_id=""):
        token = new_token()
        csrf = new_token()
        with self.connect() as connection:
            connection.execute("INSERT INTO sessions(token_hash,csrf_token,user_id,expires_at,created_at,device_id) VALUES (?,?,?,?,?,?)", (token_hash(token), csrf, user_id, utc_timestamp() + SESSION_TTL_SECONDS, utc_now(), device_id))
        return token, csrf

    def get_session(self, token):
        if not token:
            return None
        with self.connect() as connection:
            row = connection.execute("SELECT sessions.csrf_token, sessions.expires_at, sessions.device_id, users.* FROM sessions JOIN users ON users.id = sessions.user_id WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.active = 1", (token_hash(token), utc_timestamp())).fetchone()
            if not row:
                return None
            return {"user": dict(row), "account": self._account(row), "csrf": row["csrf_token"], "deviceId": row["device_id"] or ""}

    def delete_session(self, token):
        with self.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))

    def change_password(self, user, current_password, new_password):
        if not verify_password(str(current_password or ""), user["password_hash"]):
            raise AppError(422, "Joriy parol noto‘g‘ri")
        if len(str(new_password or "")) < 10:
            raise AppError(422, "Yangi parol kamida 10 belgidan iborat bo‘lishi kerak")
        with self.connect() as connection:
            connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(str(new_password)), user["id"]))
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))

    def get_settings(self):
        with self.connect() as connection:
            rows = connection.execute("SELECT key,value FROM settings").fetchall()
        settings = {row["key"]: row["value"] for row in rows}
        if "notifications" in settings:
            settings["notifications"] = json.loads(settings["notifications"])
        return settings

    def update_settings(self, values):
        allowed = {"company", "admin", "email", "phone", "address", "notifications"}
        with self.connect() as connection:
            for key in allowed:
                if key in values:
                    value = json.dumps(values[key]) if key == "notifications" else str(values[key] or "").strip()[:250] if key == "address" else required_text(values[key], key, 250)
                    connection.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
            if "admin" in values:
                connection.execute("UPDATE users SET name = ? WHERE role = 'admin'", (required_text(values["admin"], "Administrator", 120),))

    def _scope(self, user, alias="l"):
        return ("1 = 1", []) if user["role"] == "admin" else (f"{alias}.owner_id = ?", [user["id"]])

    def _payload(self, data, current=None):
        source = required_text(data.get("source", current["source"] if current else ""), "Lead manbasi", 30)
        if source not in SOURCES:
            raise AppError(422, "Lead manbasi noto‘g‘ri")
        stage = required_text(data.get("stage", current["stage"] if current else "yangi"), "Status", 40)
        if stage not in STAGES:
            raise AppError(422, "Status noto‘g‘ri")
        phone = required_text(data.get("phone", current["phone"] if current else ""), "Telefon", 30)
        values = {
            "name": required_text(data.get("name", current["name"] if current else ""), "Ism va familiya", 120),
            "phone": phone,
            "phone_normalized": self._phone(phone),
            "source": source,
            "service": required_text(data.get("service", current["service"] if current else ""), "Xizmat", 200),
            "stage": stage,
            "note": str(data.get("note", current["note"] if current else "") or "").strip()[:4000]
        }
        metadata_keys = {"ad_id": "adId", "ad_name": "adName", "adset_id": "adsetId", "adset_name": "adsetName", "campaign_id": "campaignId", "campaign_name": "campaignName", "form_id": "formId", "form_name": "formName", "platform": "platform", "ad_url": "adUrl"}
        for key, client_key in metadata_keys.items():
            current_value = current.get(key, current.get(client_key, "")) if current else ""
            values[key] = str(data.get(key, data.get(client_key, current_value)) or "").strip()[:250]
        if values["ad_url"] and not values["ad_url"].startswith(("https://", "http://")):
            raise AppError(422, "Reklama/video linki http yoki https bilan boshlanishi kerak")
        current_organic = current.get("is_organic", current.get("isOrganic")) if current else None
        organic = data.get("is_organic", data.get("isOrganic", current_organic))
        values["is_organic"] = None if organic in (None, "") else int(organic is True or str(organic).lower() in {"true", "1", "yes"})
        intent = str(data.get("intent") or classify_intent(values))
        if intent not in INTENTS:
            raise AppError(422, "Lead maqsadi noto‘g‘ri")
        values["intent"] = intent
        return values

    def _owner(self, connection, user, data, current=None):
        if user["role"] != "admin":
            return user["id"]
        raw = data.get("ownerId", current["ownerId"] if current else None)
        if raw in (None, "", 0, "0"):
            return None
        try:
            owner_id = int(raw)
        except (ValueError, TypeError):
            raise AppError(422, "Mas’ul xodim ID’si noto‘g‘ri")
        owner = connection.execute("SELECT * FROM users WHERE id = ? AND role = 'employee' AND active = 1", (owner_id,)).fetchone()
        if not owner:
            raise AppError(422, "Mas’ul xodim topilmadi")
        return owner["id"]

    def _validate_callback(self, callback, stage, note, action=""):
        if stage == "qayta-aloqa" and (not callback or not callback.get("date") or not callback.get("time") or not note):
            raise AppError(422, "Qayta aloqa uchun sana, vaqt va izoh majburiy")
        if not callback:
            return None
        scheduled = local_datetime(callback.get("date"), callback.get("time"))
        if action == "followup" and datetime.fromisoformat(scheduled) < datetime.now(timezone.utc) - timedelta(minutes=1):
            raise AppError(422, "Qayta aloqa uchun kelajakdagi vaqtni tanlang")
        return {"scheduled_at": scheduled, "note": note, "done": bool(callback.get("done", False)), "reminded": bool(callback.get("reminded", False))}

    def _add_activity(self, connection, lead_id, actor_id, title, text, created_at=None):
        connection.execute("INSERT INTO activities(lead_id,actor_id,title,text,created_at) VALUES (?,?,?,?,?)", (lead_id, actor_id, title, text[:4000], created_at or utc_now()))

    def _upsert_followup(self, connection, lead_id, callback, actor_id, note):
        if callback is None:
            connection.execute("UPDATE follow_ups SET done = 1, completed_at = ? WHERE lead_id = ? AND done = 0", (utc_now(), lead_id))
            return
        existing = connection.execute("SELECT * FROM follow_ups WHERE lead_id = ? AND done = 0 ORDER BY scheduled_at LIMIT 1", (lead_id,)).fetchone()
        reminded_at = utc_now() if callback["reminded"] else None
        if existing:
            connection.execute("UPDATE follow_ups SET scheduled_at = ?, note = ?, done = ?, reminded_at = ?, completed_at = ? WHERE id = ?", (callback["scheduled_at"], note, int(callback["done"]), reminded_at, utc_now() if callback["done"] else None, existing["id"]))
        else:
            connection.execute("INSERT INTO follow_ups(lead_id,scheduled_at,note,done,reminded_at,completed_at,created_by,created_at) VALUES (?,?,?,?,?,?,?,?)", (lead_id, callback["scheduled_at"], note, int(callback["done"]), reminded_at, utc_now() if callback["done"] else None, actor_id, utc_now()))

    def create_lead(self, user, data, external_id=None, created_at=None, created_by=None):
        with self.connect() as connection:
            values = self._payload(data)
            owner_id = self._owner(connection, user, data)
            callback = self._validate_callback(data.get("callback"), values["stage"], values["note"], data.get("action", ""))
            timestamp = created_at or utc_now()
            color = connection.execute("SELECT color FROM users WHERE id = ?", (owner_id,)).fetchone()
            columns = ["external_id", "name", "phone", "phone_normalized", "source", "service", "stage", "owner_id", "created_by", "note", "ad_id", "ad_name", "adset_id", "adset_name", "campaign_id", "campaign_name", "form_id", "form_name", "platform", "is_organic", "ad_url", "intent", "color", "created_at", "updated_at"]
            parameters = [external_id, values["name"], values["phone"], values["phone_normalized"], values["source"], values["service"], values["stage"], owner_id, created_by or user["id"], values["note"], values["ad_id"], values["ad_name"], values["adset_id"], values["adset_name"], values["campaign_id"], values["campaign_name"], values["form_id"], values["form_name"], values["platform"], values["is_organic"], values["ad_url"], values["intent"], color[0] if color else COLORS[0], timestamp, timestamp]
            statement = f"INSERT INTO leads({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})"
            if self.postgres:
                lead_id = connection.execute(statement + " RETURNING id", parameters).fetchone()["id"]
            else:
                lead_id = connection.execute(statement, parameters).lastrowid
            self._add_activity(connection, lead_id, created_by or user["id"], "Lead yaratildi", f"{values['source']} orqali tizimga qo‘shildi.", timestamp)
            if values["stage"] == "shartnoma-qildi":
                connection.execute("UPDATE leads SET contracted_at = ? WHERE id = ?", (timestamp, lead_id))
                if callback:
                    callback["done"] = True
            self._upsert_followup(connection, lead_id, callback, created_by or user["id"], values["note"])
            return self._get_lead(connection, user, lead_id)

    def update_lead(self, user, lead_id, data):
        with self.connect() as connection:
            connection.execute("BEGIN" if self.postgres else "BEGIN IMMEDIATE")
            if self.postgres:
                connection.execute("SELECT id FROM leads WHERE id = ? FOR UPDATE", (lead_id,)).fetchone()
            current = self._get_lead(connection, user, lead_id)
            if data.get("version") is not None and int(data["version"]) != current["version"]:
                raise AppError(409, "Bu lead boshqa foydalanuvchi tomonidan yangilandi. Ma’lumotni yangilab qayta urinib ko‘ring.")
            values = self._payload(data, current)
            owner_id = self._owner(connection, user, data, current)
            callback_provided = "callback" in data
            callback = self._validate_callback(data.get("callback", current["callback"]), values["stage"], values["note"], data.get("action", ""))
            if values["stage"] == "shartnoma-qildi" and callback:
                callback["done"] = True
            contracted_at = (current.get("contractedAt") or utc_now()) if values["stage"] == "shartnoma-qildi" else None
            columns = ["name", "phone", "phone_normalized", "source", "service", "stage", "owner_id", "note", "ad_id", "ad_name", "adset_id", "adset_name", "campaign_id", "campaign_name", "form_id", "form_name", "platform", "is_organic", "ad_url", "intent", "contracted_at"]
            parameters = [values["name"], values["phone"], values["phone_normalized"], values["source"], values["service"], values["stage"], owner_id, values["note"], values["ad_id"], values["ad_name"], values["adset_id"], values["adset_name"], values["campaign_id"], values["campaign_name"], values["form_id"], values["form_name"], values["platform"], values["is_organic"], values["ad_url"], values["intent"], contracted_at]
            connection.execute(f"UPDATE leads SET {','.join(f'{column} = ?' for column in columns)},version=version+1,updated_at=? WHERE id=?", [*parameters, utc_now(), lead_id])
            if callback_provided:
                self._upsert_followup(connection, lead_id, callback, user["id"], values["note"])
            action = data.get("action", "edit")
            if owner_id != current["ownerId"]:
                title, text = "Mas’ul xodim o‘zgartirildi", "Lead mas’ul xodimi yangilandi."
            elif values["stage"] != current["stage"]:
                title, text = "Bosqich yangilandi", f"“{current['stage']}”dan “{values['stage']}”ga o‘tkazildi."
            elif action == "note":
                title, text = "Izoh qo‘shildi", values["note"]
            elif action == "followup":
                title, text = "Qayta aloqa belgilandi", f"{data['callback']['date']} {data['callback']['time']} — {values['note']}"
            elif action == "snooze":
                title, text = "Eslatma kechiktirildi", f"Qayta aloqa {data['callback']['date']} {data['callback']['time']} ga ko‘chirildi."
            elif action == "complete":
                title, text = "Qayta aloqa bajarildi", "Rejalashtirilgan qo‘ng‘iroq bajarildi."
            else:
                title, text = "Ma’lumotlar tahrirlandi", "Lead ma’lumotlari yangilandi."
            self._add_activity(connection, lead_id, user["id"], title, text)
            return self._get_lead(connection, user, lead_id)

    def delete_lead(self, user, lead_id):
        if user["role"] != "admin":
            raise AppError(403, "Leadni o‘chirish faqat administrator uchun")
        with self.connect() as connection:
            current = self._get_lead(connection, user, lead_id)
            connection.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
            return current

    def _get_lead(self, connection, user, lead_id):
        scope, params = self._scope(user)
        row = connection.execute(f"SELECT l.*, owner.name AS owner_name, owner.color AS owner_color, creator.name AS creator_name FROM leads l LEFT JOIN users owner ON owner.id = l.owner_id LEFT JOIN users creator ON creator.id = l.created_by WHERE l.id = ? AND {scope}", [lead_id, *params]).fetchone()
        if not row:
            raise AppError(404, "Lead topilmadi yoki ruxsatingiz yo‘q")
        return self._serialize_leads(connection, [row])[0]

    def list_leads(self, user, filters=None):
        filters = filters or {}
        with self.connect() as connection:
            scope, params = self._scope(user)
            conditions = [scope]
            if filters.get("q"):
                query = f"%{filters['q'].lower()}%"
                conditions.append("(LOWER(l.name) LIKE ? OR l.phone_normalized LIKE ? OR LOWER(l.service) LIKE ?)")
                digits = "".join(character for character in filters["q"] if character.isdigit())
                params.extend([query, f"%{digits}%", query])
            if filters.get("stage") and filters["stage"] != "all":
                conditions.append("l.stage = ?")
                params.append(filters["stage"])
            if filters.get("source") and filters["source"] != "all":
                conditions.append("l.source = ?")
                params.append(filters["source"])
            if filters.get("owner_id"):
                conditions.append("l.owner_id = ?")
                params.append(int(filters["owner_id"]))
            if filters.get("date_from"):
                conditions.append("l.created_at >= ?")
                params.append(filters["date_from"])
            if filters.get("date_to"):
                conditions.append("l.created_at <= ?")
                params.append(filters["date_to"])
            limit = min(max(int(filters.get("limit", 1000)), 1), 5000)
            offset = max(int(filters.get("offset", 0)), 0)
            rows = connection.execute(f"SELECT l.*, owner.name AS owner_name, owner.color AS owner_color, creator.name AS creator_name FROM leads l LEFT JOIN users owner ON owner.id = l.owner_id LEFT JOIN users creator ON creator.id = l.created_by WHERE {' AND '.join(conditions)} ORDER BY l.created_at DESC LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
            return self._serialize_leads(connection, rows)

    def _serialize_leads(self, connection, rows):
        if not rows:
            return []
        ids = [row["id"] for row in rows]
        placeholders = ",".join("?" for _ in ids)
        followups = connection.execute(f"SELECT * FROM follow_ups WHERE lead_id IN ({placeholders}) ORDER BY created_at", ids).fetchall()
        activities = connection.execute(f"SELECT activities.*, users.name AS actor_name FROM activities LEFT JOIN users ON users.id = activities.actor_id WHERE lead_id IN ({placeholders}) ORDER BY created_at DESC", ids).fetchall()
        followup_map, history_map = {}, {}
        for followup in followups:
            existing = followup_map.get(followup["lead_id"])
            if not existing or not followup["done"] or (existing["done"] and followup["created_at"] >= existing["created_at"]):
                followup_map[followup["lead_id"]] = followup
        for item in activities:
            history_map.setdefault(item["lead_id"], []).append({"title": item["title"], "text": item["text"], "actor": item["actor_name"] or "Integratsiya", "date": item["created_at"]})
        result = []
        for row in rows:
            followup = followup_map.get(row["id"])
            callback = None
            if followup:
                date, time = local_parts(followup["scheduled_at"])
                callback = {"date": date, "time": time, "done": bool(followup["done"]), "reminded": bool(followup["reminded_at"]), "remindedAt": followup["reminded_at"], "completedAt": followup["completed_at"]}
            result.append({
                "id": row["id"], "externalId": row["external_id"], "name": row["name"], "phone": row["phone"], "source": row["source"],
                "service": row["service"], "stage": row["stage"], "ownerId": row["owner_id"], "owner": row["owner_name"] or "Taqsimlanmagan",
                "adId": row["ad_id"], "adName": row["ad_name"], "adsetId": row["adset_id"], "adsetName": row["adset_name"], "campaignId": row["campaign_id"], "campaignName": row["campaign_name"], "formId": row["form_id"], "formName": row["form_name"], "platform": row["platform"], "isOrganic": None if row["is_organic"] is None else bool(row["is_organic"]), "adUrl": row["ad_url"], "intent": row["intent"],
                "createdBy": row["created_by"], "createdByName": row["creator_name"], "note": row["note"], "color": row["owner_color"] or row["color"],
                "version": row["version"], "createdAt": row["created_at"], "updatedAt": row["updated_at"], "contractedAt": row["contracted_at"], "callback": callback,
                "history": history_map.get(row["id"], [])
            })
        return result

    def bootstrap(self, user):
        with self.connect() as connection:
            if user["role"] == "admin":
                operators = connection.execute("SELECT * FROM users WHERE role = 'employee' AND active = 1 ORDER BY id").fetchall()
            else:
                operators = connection.execute("SELECT * FROM users WHERE id = ? AND active = 1", (user["id"],)).fetchall()
            return {"leads": self.list_leads(user), "operators": [self._operator(row) for row in operators], "settings": self.get_settings()}

    def create_operator(self, data):
        name = required_text(data.get("name"), "Ism va familiya", 120)
        email = required_text(data.get("email"), "Email yoki telefon", 180).lower()
        digits = "".join(character for character in email if character.isdigit())
        if len(digits) >= 9 and (email.startswith("+") or email[0].isdigit()):
            email = f"+{digits}"
        password = required_text(data.get("password"), "Vaqtinchalik parol", 200)
        if len(password) < 10:
            raise AppError(422, "Parol kamida 10 belgidan iborat bo‘lishi kerak")
        role = str(data.get("role", "employee") or "employee")
        if role not in {"admin", "employee"}:
            raise AppError(422, "Rol admin yoki employee bo‘lishi kerak")
        with self.connect() as connection:
            if connection.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                raise AppError(409, "Bu email bilan foydalanuvchi mavjud")
            user_id = self._insert_user(connection, name, email, password, role, required_text(data.get("jobTitle", "Operator"), "Lavozim", 80), str(data.get("phone", ""))[:30], COLORS[connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] % len(COLORS)])
            return self._operator(connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def update_operator(self, operator_id, data):
        with self.connect() as connection:
            operator = connection.execute("SELECT * FROM users WHERE id = ? AND role = 'employee' AND active = 1", (operator_id,)).fetchone()
            if not operator:
                raise AppError(404, "Xodim topilmadi")
            name = required_text(data.get("name", operator["name"]), "Ism va familiya", 120)
            email = required_text(data.get("email", operator["email"]), "Email yoki telefon", 180).lower()
            digits = "".join(character for character in email if character.isdigit())
            if len(digits) >= 9 and (email.startswith("+") or email[0].isdigit()):
                email = f"+{digits}"
            if connection.execute("SELECT 1 FROM users WHERE email = ? AND id != ?", (email, operator_id)).fetchone():
                raise AppError(409, "Bu email bilan foydalanuvchi mavjud")
            phone = str(data.get("phone", operator["phone"]))[:30]
            password = data.get("password")
            if password is not None:
                password = required_text(password, "Vaqtinchalik parol", 200)
                if len(password) < 10:
                    raise AppError(422, "Parol kamida 10 belgidan iborat bo‘lishi kerak")
                connection.execute("UPDATE users SET name = ?, email = ?, phone = ?, password_hash = ? WHERE id = ?", (name, email, phone, hash_password(password), operator_id))
                connection.execute("DELETE FROM sessions WHERE user_id = ?", (operator_id,))
            else:
                connection.execute("UPDATE users SET name = ?, email = ?, phone = ? WHERE id = ?", (name, email, phone, operator_id))
            return self._operator(connection.execute("SELECT * FROM users WHERE id = ?", (operator_id,)).fetchone())

    def due_reminders(self, user):
        scope, params = self._scope(user)
        with self.connect() as connection:
            rows = connection.execute(f"SELECT DISTINCT l.*, owner.name AS owner_name, owner.color AS owner_color, creator.name AS creator_name FROM leads l LEFT JOIN users owner ON owner.id = l.owner_id LEFT JOIN users creator ON creator.id = l.created_by JOIN follow_ups f ON f.lead_id = l.id WHERE f.done = 0 AND f.reminded_at IS NULL AND f.scheduled_at <= ? AND {scope} ORDER BY f.scheduled_at", [utc_now(), *params]).fetchall()
            return self._serialize_leads(connection, rows)

    def acknowledge_reminder(self, user, lead_id):
        with self.connect() as connection:
            self._get_lead(connection, user, lead_id)
            connection.execute("UPDATE follow_ups SET reminded_at = ? WHERE lead_id = ? AND done = 0 AND reminded_at IS NULL", (utc_now(), lead_id))

    def import_sheet_rows(self, rows, admin, check_phone=True):
        imported, duplicates, errors = [], [], []
        with self.connect() as connection:
            existing_ids = {row["external_id"] for row in connection.execute("SELECT external_id FROM leads WHERE external_id IS NOT NULL").fetchall()}
            owner_ids = {row["name"].casefold(): row["id"] for row in connection.execute("SELECT id,name FROM users WHERE role = 'employee' AND active = 1").fetchall()}
        for index, row in enumerate(rows):
            try:
                external_id = required_text(row.get("external_id") or row.get("row_id"), f"{index + 1}-qator external_id", 120)
                if external_id in existing_ids:
                    duplicates.append(external_id)
                    continue
                owner_email = str(row.get("owner_email") or "").lower()
                owner_id = None
                if owner_email:
                    owner = self.user_by_email(owner_email)
                    if not owner or owner["role"] != "employee":
                        raise AppError(422, "owner_email bo‘yicha xodim topilmadi")
                    owner_id = owner["id"]
                owner_name = str(row.get("owner_name") or "").strip()
                if owner_name and not owner_id:
                    owner_id = owner_ids.get(owner_name.casefold())
                source_map = {"ig": "Instagram", "instagram": "Instagram", "tg": "Telegram", "telegram": "Telegram", "fb": "Facebook", "facebook": "Facebook"}
                source_key = str(row.get("source", "Sayt")).strip().lower()
                stage = row.get("stage") if row.get("stage") in STAGES else "yangi"
                note = str(row.get("note", ""))
                if stage == "qayta-aloqa":
                    stage = "yangi"
                    note = f"{note}\nSheet statusi: Qayta aloqa" if note else "Sheet statusi: Qayta aloqa"
                if owner_name and not owner_id and owner_name.casefold() not in note.casefold():
                    note = f"{note}\nOperator: {owner_name}" if note else f"Operator: {owner_name}"
                data = {
                    "name": row.get("name"), "phone": row.get("phone"), "source": source_map.get(source_key, "Sayt"),
                    "service": row.get("service") or row.get("form_name") or "Konsultatsiya", "stage": stage, "note": note, "ownerId": owner_id,
                    "ad_id": row.get("ad_id", ""), "ad_name": row.get("ad_name", ""), "adset_id": row.get("adset_id", ""), "adset_name": row.get("adset_name", ""),
                    "campaign_id": row.get("campaign_id", ""), "campaign_name": row.get("campaign_name", ""), "form_id": row.get("form_id", ""), "form_name": row.get("form_name", ""),
                    "platform": source_key, "is_organic": row.get("is_organic"), "ad_url": row.get("ad_url", ""), "intent": row.get("intent") or classify_intent(row)
                }
                with self.connect() as connection:
                    if check_phone and connection.execute("SELECT 1 FROM leads WHERE phone_normalized = ? AND source = ?", (self._phone(data["phone"]), data["source"])).fetchone():
                        duplicates.append(external_id)
                        continue
                lead = self.create_lead(admin, data, external_id=external_id, created_at=external_datetime(row.get("created_time")), created_by=owner_id or admin["id"])
                existing_ids.add(external_id)
                imported.append({"external_id": external_id, "id": lead["id"]})
            except AppError as error:
                errors.append({"row": index + 1, "message": error.message})
        return {"imported": imported, "duplicates": duplicates, "errors": errors}

    def import_legacy_snapshot(self, snapshot):
        if not isinstance(snapshot, dict):
            raise AppError(422, "Migratsiya ma’lumotlari obyekt bo‘lishi kerak")
        imported = {}
        with self.connect() as connection:
            for table, columns in LEGACY_COLUMNS.items():
                rows = snapshot.get(table, [])
                if not isinstance(rows, list) or len(rows) > 10000:
                    raise AppError(422, f"{table} migratsiya ro‘yxati noto‘g‘ri")
                imported[table] = 0
                for row in rows:
                    if not isinstance(row, dict):
                        raise AppError(422, f"{table} qatori obyekt bo‘lishi kerak")
                    placeholders = ",".join("?" for _ in columns)
                    parameters = [row.get(column) for column in columns]
                    if table == "settings":
                        statement = "INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value"
                    elif self.postgres:
                        statement = f"INSERT INTO {table}({','.join(columns)}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                    else:
                        statement = f"INSERT OR IGNORE INTO {table}({','.join(columns)}) VALUES ({placeholders})"
                    cursor = connection.execute(statement, parameters)
                    imported[table] += max(cursor.rowcount, 0)
            if self.postgres:
                for table in ["users", "leads", "follow_ups", "activities"]:
                    maximum = connection.execute(f"SELECT MAX(id) AS id FROM {table}").fetchone()["id"]
                    if maximum is not None:
                        connection.execute(f"SELECT setval(pg_get_serial_sequence('{table}','id'), ?)", (maximum,))
        return imported

    def report(self, user, period="weekly", anchor=None):
        if period not in {"daily", "weekly", "monthly"}:
            raise AppError(422, "Hisobot davri daily, weekly yoki monthly bo‘lishi kerak")
        try:
            anchor_date = datetime.fromisoformat(anchor).date() if anchor else datetime.now(APP_TIMEZONE).date()
        except ValueError:
            raise AppError(422, "Hisobot sanasi noto‘g‘ri")
        if period == "daily":
            start = anchor_date
            end = start + timedelta(days=1)
            label = start.strftime("%d.%m.%Y")
        elif period == "weekly":
            start = anchor_date - timedelta(days=anchor_date.weekday())
            end = start + timedelta(days=7)
            label = f"{start.strftime('%d.%m.%Y')} – {(end - timedelta(days=1)).strftime('%d.%m.%Y')}"
        else:
            start = anchor_date.replace(day=1)
            end = datetime(start.year + (1 if start.month == 12 else 0), 1 if start.month == 12 else start.month + 1, 1).date()
            month_names = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"]
            label = f"{month_names[start.month - 1]} {start.year}"
        start_utc = datetime.combine(start, datetime.min.time(), tzinfo=APP_TIMEZONE).astimezone(timezone.utc).isoformat()
        end_utc = datetime.combine(end, datetime.min.time(), tzinfo=APP_TIMEZONE).astimezone(timezone.utc).isoformat()
        with self.connect() as connection:
            if user["role"] == "admin":
                operators = connection.execute("SELECT * FROM users WHERE role = 'employee' AND active = 1 ORDER BY id").fetchall()
            else:
                operators = connection.execute("SELECT * FROM users WHERE id = ? AND active = 1", (user["id"],)).fetchall()
            employees = []
            stage_keys = ["yangi", "kotarmadi", "band", "qiziqdi", "oylab-koradi", "meeting", "qayta-aloqa", "shartnoma", "shartnoma-qildi", "kuzga", "kerak-emas", "sifatsiz"]
            for operator in operators:
                rows = connection.execute("SELECT stage FROM leads WHERE owner_id = ? AND created_at >= ? AND created_at < ?", (operator["id"], start_utc, end_utc)).fetchall()
                stage_counts = {key: 0 for key in stage_keys}
                for row in rows:
                    stage_counts[row["stage"]] = stage_counts.get(row["stage"], 0) + 1
                contracts = connection.execute("SELECT COUNT(*) FROM leads WHERE owner_id = ? AND contracted_at >= ? AND contracted_at < ?", (operator["id"], start_utc, end_utc)).fetchone()[0]
                calls = connection.execute("SELECT COUNT(*) FROM follow_ups f JOIN leads l ON l.id = f.lead_id WHERE l.owner_id = ? AND f.done = 1 AND f.completed_at >= ? AND f.completed_at < ?", (operator["id"], start_utc, end_utc)).fetchone()[0]
                total = len(rows)
                qualified = sum(stage_counts.get(stage, 0) for stage in ["qiziqdi", "meeting", "shartnoma", "shartnoma-qildi"])
                employees.append({
                    "id": operator["id"], "name": operator["name"], "total": total, "calls": calls,
                    "interested": stage_counts["qiziqdi"], "qualified": qualified, "unqualified": stage_counts["sifatsiz"],
                    "contracts": contracts, "conversion": round(contracts / total * 100, 1) if total else 0, "stages": stage_counts
                })
            summary_keys = ["total", "calls", "interested", "qualified", "unqualified", "contracts"]
            summary = {key: sum(employee[key] for employee in employees) for key in summary_keys}
            summary["conversion"] = round(summary["contracts"] / summary["total"] * 100, 1) if summary["total"] else 0
            return {"period": period, "label": label, "anchor": start.isoformat(), "start": start_utc, "end": end_utc, "summary": summary, "employees": employees}
