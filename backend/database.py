import json
import sqlite3
from datetime import datetime, timedelta, timezone

from .config import ADMIN_EMAIL, ADMIN_PASSWORD, APP_TIMEZONE, DATABASE_PATH, DEMO_MODE, DEMO_PASSWORD, SESSION_TTL_SECONDS
from .security import hash_password, new_token, token_hash, utc_timestamp, verify_password
from .seed import LEADS, OPERATORS

STAGES = {"yangi", "kotarmadi", "band", "qiziqdi", "oylab-koradi", "meeting", "qayta-aloqa", "shartnoma", "shartnoma-qildi", "kuzga", "kerak-emas", "sifatsiz"}
SOURCES = {"Instagram", "Telegram", "Sayt"}
COLORS = ["avatar-blue", "avatar-green", "avatar-purple", "avatar-amber", "avatar-red", "avatar-cyan", "avatar-gray"]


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


def required_text(value, field, maximum):
    text = str(value or "").strip()
    if not text:
        raise AppError(422, f"{field} majburiy")
    if len(text) > maximum:
        raise AppError(422, f"{field} {maximum} belgidan oshmasligi kerak")
    return text


class Database:
    def __init__(self, path=DATABASE_PATH):
        self.path = str(path)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def initialize(self):
        with self.connect() as connection:
            connection.executescript("""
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
            """)
            user_count = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if user_count == 0:
                if DEMO_MODE:
                    for name, email, job_title, phone, color in OPERATORS:
                        self._insert_user(connection, name, email, DEMO_PASSWORD, "employee", job_title, phone, color)
                    self._insert_user(connection, "Azizbek Aliyev", ADMIN_EMAIL, DEMO_PASSWORD, "admin", "Administrator", "+998 71 200 00 00", "avatar-navy")
                else:
                    if len(ADMIN_PASSWORD) < 10:
                        raise RuntimeError("Production uchun kamida 10 belgili ADMIN_PASSWORD kerak")
                    self._insert_user(connection, "Azizbek Aliyev", ADMIN_EMAIL, ADMIN_PASSWORD, "admin", "Administrator", "+998 71 200 00 00", "avatar-navy")
            defaults = {
                "company": "Forever Study Consulting", "admin": "Azizbek Aliyev", "email": "info@foreverstudy.uz",
                "phone": "+998 71 200 00 00", "address": "Toshkent shahri, Mirzo Ulug‘bek tumani",
                "notifications": json.dumps({"newLead": True, "callback": True, "dailyReport": False})
            }
            for key, value in defaults.items():
                connection.execute("INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", (key, value))
            if DEMO_MODE and connection.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0:
                self._seed_leads(connection)
            connection.execute("DELETE FROM sessions WHERE expires_at < ?", (utc_timestamp(),))

    def _insert_user(self, connection, name, email, password, role, job_title, phone, color):
        cursor = connection.execute("INSERT INTO users(name,email,password_hash,role,job_title,phone,color,created_at) VALUES (?,?,?,?,?,?,?,?)", (name, email.lower(), hash_password(password), role, job_title, phone, color, utc_now()))
        return cursor.lastrowid

    def _seed_leads(self, connection):
        now = datetime.now(APP_TIMEZONE)
        owner_ids = {int(email.split("@")[0].replace("operator", "")): row["id"] for name, email, *rest in OPERATORS for row in connection.execute("SELECT id,email FROM users WHERE email = ?", (email,)).fetchall()}
        for index, (name, phone, stage, source, service, days, callback_day, callback_time, owner_index, note) in enumerate(LEADS):
            created = (now - timedelta(days=days, hours=-(9 + index % 8 - now.hour), minutes=-(index * 7 % 60 - now.minute))).astimezone(timezone.utc).isoformat(timespec="seconds")
            owner_id = owner_ids[owner_index]
            cursor = connection.execute("INSERT INTO leads(external_id,name,phone,phone_normalized,source,service,stage,owner_id,created_by,note,color,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (f"demo-{index + 1}", name, phone, self._phone(phone), source, service, stage, owner_id, owner_id, note, COLORS[(owner_index - 1) % len(COLORS)], created, created))
            lead_id = cursor.lastrowid
            connection.execute("INSERT INTO activities(lead_id,actor_id,title,text,created_at) VALUES (?,?,?,?,?)", (lead_id, owner_id, "Lead yaratildi", f"{source} orqali tizimga qo‘shildi.", created))
            if callback_day is not None:
                callback = now + timedelta(days=callback_day)
                scheduled = local_datetime(callback.date().isoformat(), callback_time)
                connection.execute("INSERT INTO follow_ups(lead_id,scheduled_at,note,created_by,created_at) VALUES (?,?,?,?,?)", (lead_id, scheduled, note, owner_id, created))

    def _phone(self, phone):
        normalized = "".join(character for character in str(phone or "") if character.isdigit())
        if not 9 <= len(normalized) <= 15:
            raise AppError(422, "Telefon raqam 9–15 ta raqamdan iborat bo‘lishi kerak")
        return normalized

    def _account(self, row):
        admin = row["role"] == "admin"
        return {"id": "admin" if admin else f"employee-{row['id']}", "userId": row["id"], "name": row["name"], "role": row["role"], "operatorId": None if admin else row["id"], "email": row["email"]}

    def _operator(self, row):
        return {"id": row["id"], "name": row["name"], "role": row["job_title"], "systemRole": row["role"], "phone": row["phone"], "email": row["email"], "online": bool(row["online"]), "color": row["color"]}

    def user_by_email(self, email):
        with self.connect() as connection:
            return connection.execute("SELECT * FROM users WHERE email = ? AND active = 1", (str(email or "").lower(),)).fetchone()

    def create_session(self, user_id):
        token = new_token()
        csrf = new_token()
        with self.connect() as connection:
            connection.execute("INSERT INTO sessions(token_hash,csrf_token,user_id,expires_at,created_at) VALUES (?,?,?,?,?)", (token_hash(token), csrf, user_id, utc_timestamp() + SESSION_TTL_SECONDS, utc_now()))
        return token, csrf

    def get_session(self, token):
        if not token:
            return None
        with self.connect() as connection:
            row = connection.execute("SELECT sessions.csrf_token, sessions.expires_at, users.* FROM sessions JOIN users ON users.id = sessions.user_id WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.active = 1", (token_hash(token), utc_timestamp())).fetchone()
            if not row:
                return None
            return {"user": dict(row), "account": self._account(row), "csrf": row["csrf_token"]}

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
        return {
            "name": required_text(data.get("name", current["name"] if current else ""), "Ism va familiya", 120),
            "phone": phone,
            "phone_normalized": self._phone(phone),
            "source": source,
            "service": required_text(data.get("service", current["service"] if current else ""), "Xizmat", 200),
            "stage": stage,
            "note": str(data.get("note", current["note"] if current else "") or "").strip()[:4000]
        }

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
            cursor = connection.execute("INSERT INTO leads(external_id,name,phone,phone_normalized,source,service,stage,owner_id,created_by,note,color,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (external_id, values["name"], values["phone"], values["phone_normalized"], values["source"], values["service"], values["stage"], owner_id, created_by or user["id"], values["note"], color[0] if color else COLORS[0], timestamp, timestamp))
            lead_id = cursor.lastrowid
            self._add_activity(connection, lead_id, created_by or user["id"], "Lead yaratildi", f"{values['source']} orqali tizimga qo‘shildi.", timestamp)
            if values["stage"] == "shartnoma-qildi" and callback:
                callback["done"] = True
            self._upsert_followup(connection, lead_id, callback, created_by or user["id"], values["note"])
            return self._get_lead(connection, user, lead_id)

    def update_lead(self, user, lead_id, data):
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = self._get_lead(connection, user, lead_id)
            if data.get("version") is not None and int(data["version"]) != current["version"]:
                raise AppError(409, "Bu lead boshqa foydalanuvchi tomonidan yangilandi. Ma’lumotni yangilab qayta urinib ko‘ring.")
            values = self._payload(data, current)
            owner_id = self._owner(connection, user, data, current)
            callback_provided = "callback" in data
            callback = self._validate_callback(data.get("callback", current["callback"]), values["stage"], values["note"], data.get("action", ""))
            if values["stage"] == "shartnoma-qildi" and callback:
                callback["done"] = True
            connection.execute("UPDATE leads SET name=?,phone=?,phone_normalized=?,source=?,service=?,stage=?,owner_id=?,note=?,version=version+1,updated_at=? WHERE id=?", (values["name"], values["phone"], values["phone_normalized"], values["source"], values["service"], values["stage"], owner_id, values["note"], utc_now(), lead_id))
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
                "createdBy": row["created_by"], "createdByName": row["creator_name"], "note": row["note"], "color": row["owner_color"] or row["color"],
                "version": row["version"], "createdAt": row["created_at"], "updatedAt": row["updated_at"], "callback": callback,
                "history": history_map.get(row["id"], [])
            })
        return result

    def bootstrap(self, user):
        with self.connect() as connection:
            if user["role"] == "admin":
                operators = connection.execute("SELECT * FROM users WHERE role = 'employee' AND active = 1 ORDER BY id").fetchall()
            else:
                operators = connection.execute("SELECT * FROM users WHERE id = ? AND active = 1", (user["id"],)).fetchall()
            return {"leads": self.list_leads(user), "operators": [self._operator(row) for row in operators], "settings": self.get_settings(), "demoMode": DEMO_MODE}

    def create_operator(self, data):
        name = required_text(data.get("name"), "Ism va familiya", 120)
        email = required_text(data.get("email"), "Email", 180).lower()
        password = required_text(data.get("password"), "Vaqtinchalik parol", 200)
        if len(password) < 10:
            raise AppError(422, "Parol kamida 10 belgidan iborat bo‘lishi kerak")
        with self.connect() as connection:
            if connection.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                raise AppError(409, "Bu email bilan foydalanuvchi mavjud")
            user_id = self._insert_user(connection, name, email, password, "employee", required_text(data.get("jobTitle", "Operator"), "Lavozim", 80), str(data.get("phone", ""))[:30], COLORS[connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] % len(COLORS)])
            return self._operator(connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def due_reminders(self, user):
        scope, params = self._scope(user)
        with self.connect() as connection:
            rows = connection.execute(f"SELECT DISTINCT l.*, owner.name AS owner_name, owner.color AS owner_color, creator.name AS creator_name FROM leads l LEFT JOIN users owner ON owner.id = l.owner_id LEFT JOIN users creator ON creator.id = l.created_by JOIN follow_ups f ON f.lead_id = l.id WHERE f.done = 0 AND f.reminded_at IS NULL AND f.scheduled_at <= ? AND {scope} ORDER BY f.scheduled_at", [utc_now(), *params]).fetchall()
            return self._serialize_leads(connection, rows)

    def acknowledge_reminder(self, user, lead_id):
        with self.connect() as connection:
            self._get_lead(connection, user, lead_id)
            connection.execute("UPDATE follow_ups SET reminded_at = ? WHERE lead_id = ? AND done = 0 AND reminded_at IS NULL", (utc_now(), lead_id))

    def import_sheet_rows(self, rows, admin):
        imported, duplicates, errors = [], [], []
        for index, row in enumerate(rows):
            try:
                external_id = required_text(row.get("external_id") or row.get("row_id"), f"{index + 1}-qator external_id", 120)
                with self.connect() as connection:
                    if connection.execute("SELECT 1 FROM leads WHERE external_id = ?", (external_id,)).fetchone():
                        duplicates.append(external_id)
                        continue
                owner_email = str(row.get("owner_email") or "").lower()
                owner_id = None
                if owner_email:
                    owner = self.user_by_email(owner_email)
                    if not owner or owner["role"] != "employee":
                        raise AppError(422, "owner_email bo‘yicha xodim topilmadi")
                    owner_id = owner["id"]
                data = {"name": row.get("name"), "phone": row.get("phone"), "source": row.get("source", "Sayt"), "service": row.get("service", "Konsultatsiya"), "stage": "yangi", "note": row.get("note", ""), "ownerId": owner_id}
                lead = self.create_lead(admin, data, external_id=external_id, created_by=owner_id or admin["id"])
                imported.append({"external_id": external_id, "id": lead["id"]})
            except AppError as error:
                errors.append({"row": index + 1, "message": error.message})
        return {"imported": imported, "duplicates": duplicates, "errors": errors}

    def reset_demo(self, user):
        if not DEMO_MODE:
            raise AppError(404, "Demo rejim o‘chirilgan")
        with self.connect() as connection:
            connection.execute("DELETE FROM leads")
            self._seed_leads(connection)
