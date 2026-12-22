from .database import utc_now

MIGRATION_NAME = "student_pipeline_v1"
V2_MIGRATION_NAME = "student_pipeline_v2"
V3_MIGRATION_NAME = "student_pipeline_v3"
STUDENT_TABLES = (
    "students", "student_source_links", "student_import_rows", "student_documents",
    "student_translations", "student_applications", "student_finances", "student_visas",
    "student_departures", "student_tasks", "student_activities", "student_files",
)
SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_uid TEXT NOT NULL UNIQUE,
    lead_id INTEGER REFERENCES leads(id) ON DELETE SET NULL,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    contract_number TEXT NOT NULL DEFAULT '',
    contract_date TEXT NOT NULL DEFAULT '',
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    degree TEXT NOT NULL DEFAULT '',
    intake_season TEXT NOT NULL DEFAULT '',
    intake_year INTEGER,
    overall_stage TEXT NOT NULL DEFAULT 'unknown',
    stage_override INTEGER NOT NULL DEFAULT 0,
    stage_override_reason TEXT NOT NULL DEFAULT '',
    selected_application_id INTEGER,
    active INTEGER NOT NULL DEFAULT 1,
    note TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_source_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    sheet_id TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    source_row INTEGER NOT NULL,
    row_hash TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    UNIQUE(sheet_id,sheet_name,source_row)
);
CREATE TABLE IF NOT EXISTS student_import_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    source_row INTEGER NOT NULL,
    row_hash TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    normalized_name TEXT NOT NULL DEFAULT '',
    identity_status TEXT NOT NULL DEFAULT 'pending',
    proposed_student_id INTEGER REFERENCES students(id) ON DELETE SET NULL,
    message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(sheet_id,sheet_name,source_row)
);
CREATE TABLE IF NOT EXISTS student_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    document_type TEXT NOT NULL,
    required INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'unknown',
    missing_reason TEXT NOT NULL DEFAULT '',
    deadline TEXT NOT NULL DEFAULT '',
    file_id INTEGER,
    note TEXT NOT NULL DEFAULT '',
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(student_id,document_type)
);
CREATE TABLE IF NOT EXISTS student_translations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL UNIQUE REFERENCES students(id) ON DELETE CASCADE,
    translation_status TEXT NOT NULL DEFAULT 'unknown',
    apostille_status TEXT NOT NULL DEFAULT 'unknown',
    submitted_at TEXT NOT NULL DEFAULT '',
    ready_at TEXT NOT NULL DEFAULT '',
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_uid TEXT NOT NULL UNIQUE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    university_slot INTEGER NOT NULL CHECK(university_slot BETWEEN 1 AND 3),
    university_name TEXT NOT NULL DEFAULT '',
    degree TEXT NOT NULL DEFAULT '',
    major TEXT NOT NULL DEFAULT '',
    application_deadline TEXT NOT NULL DEFAULT '',
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    registration_status TEXT NOT NULL DEFAULT 'unknown',
    registration_submitted_at TEXT NOT NULL DEFAULT '',
    application_number TEXT NOT NULL DEFAULT '',
    document_send_status TEXT NOT NULL DEFAULT 'unknown',
    sent_at TEXT NOT NULL DEFAULT '',
    tracking_number TEXT NOT NULL DEFAULT '',
    delivered_at TEXT NOT NULL DEFAULT '',
    interview_status TEXT NOT NULL DEFAULT 'unknown',
    interview_at TEXT NOT NULL DEFAULT '',
    interview_link TEXT NOT NULL DEFAULT '',
    interview_note TEXT NOT NULL DEFAULT '',
    admission_status TEXT NOT NULL DEFAULT 'unknown',
    admission_result_at TEXT NOT NULL DEFAULT '',
    admission_letter_file_id INTEGER,
    scholarship_amount NUMERIC,
    scholarship_currency TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(student_id,university_slot)
);
CREATE TABLE IF NOT EXISTS student_finances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    application_id INTEGER REFERENCES student_applications(id) ON DELETE SET NULL,
    finance_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'unknown',
    amount NUMERIC,
    currency TEXT NOT NULL DEFAULT '',
    scholarship_amount NUMERIC,
    amount_paid NUMERIC,
    remaining_amount NUMERIC,
    due_date TEXT NOT NULL DEFAULT '',
    paid_at TEXT NOT NULL DEFAULT '',
    invoice_file_id INTEGER,
    receipt_file_id INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_visas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL UNIQUE REFERENCES students(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'unknown',
    visa_type TEXT NOT NULL DEFAULT '',
    submitted_at TEXT NOT NULL DEFAULT '',
    expected_result_at TEXT NOT NULL DEFAULT '',
    result_at TEXT NOT NULL DEFAULT '',
    rejection_reason TEXT NOT NULL DEFAULT '',
    visa_file_id INTEGER,
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_departures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL UNIQUE REFERENCES students(id) ON DELETE CASCADE,
    ticket_status TEXT NOT NULL DEFAULT 'unknown',
    accommodation_status TEXT NOT NULL DEFAULT 'unknown',
    departure_at TEXT NOT NULL DEFAULT '',
    arrived_at TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    application_id INTEGER REFERENCES student_applications(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    due_at TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    completed_at TEXT,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    application_id INTEGER REFERENCES student_applications(id) ON DELETE SET NULL,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    field_name TEXT NOT NULL DEFAULT '',
    old_value TEXT NOT NULL DEFAULT '',
    new_value TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'crm',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    application_id INTEGER REFERENCES student_applications(id) ON DELETE SET NULL,
    category TEXT NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);
"""
INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_students_stage ON students(active,overall_stage)",
    "CREATE INDEX IF NOT EXISTS idx_students_owner ON students(owner_id,active)",
    "CREATE INDEX IF NOT EXISTS idx_students_intake ON students(intake_season,intake_year)",
    "CREATE INDEX IF NOT EXISTS idx_students_degree ON students(degree)",
    "CREATE INDEX IF NOT EXISTS idx_student_links_student ON student_source_links(student_id)",
    "CREATE INDEX IF NOT EXISTS idx_student_import_status ON student_import_rows(identity_status)",
    "CREATE INDEX IF NOT EXISTS idx_student_documents_status ON student_documents(status,deadline)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_university ON student_applications(university_name)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_owner ON student_applications(owner_id)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_registration ON student_applications(registration_status)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_send ON student_applications(document_send_status)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_interview ON student_applications(interview_status,interview_at)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_admission ON student_applications(admission_status,admission_result_at)",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_deadline ON student_applications(application_deadline)",
    "CREATE INDEX IF NOT EXISTS idx_student_finances_status ON student_finances(finance_type,status)",
    "CREATE INDEX IF NOT EXISTS idx_student_finances_student ON student_finances(student_id)",
    "CREATE INDEX IF NOT EXISTS idx_student_visas_status ON student_visas(status)",
    "CREATE INDEX IF NOT EXISTS idx_student_tasks_due ON student_tasks(status,due_at)",
    "CREATE INDEX IF NOT EXISTS idx_student_tasks_owner ON student_tasks(owner_id,status)",
    "CREATE INDEX IF NOT EXISTS idx_student_activities_student ON student_activities(student_id,created_at)",
    "CREATE INDEX IF NOT EXISTS idx_student_files_student ON student_files(student_id)",
)


V2_SCHEMA = """
CREATE TABLE IF NOT EXISTS branches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS universities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL DEFAULT 'Korea',
    city TEXT NOT NULL DEFAULT '',
    degrees TEXT NOT NULL DEFAULT '',
    tracks TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    application_id INTEGER REFERENCES student_applications(id) ON DELETE CASCADE,
    task_id INTEGER REFERENCES student_tasks(id) ON DELETE SET NULL,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'blue',
    due_at TEXT NOT NULL DEFAULT '',
    timezone TEXT NOT NULL DEFAULT 'Asia/Tashkent',
    status TEXT NOT NULL DEFAULT 'active',
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    dedupe_key TEXT NOT NULL UNIQUE,
    completed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""
V2_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_students_documents_status ON students(documents_status)",
    "CREATE INDEX IF NOT EXISTS idx_students_branch ON students(branch_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_students_lead_unique ON students(lead_id) WHERE lead_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_student_apps_active ON student_applications(active,university_slot,pipeline_stage)",
    "CREATE INDEX IF NOT EXISTS idx_student_notifications_status ON student_notifications(status,due_at)",
    "CREATE INDEX IF NOT EXISTS idx_student_notifications_student ON student_notifications(student_id,status)",
)


def add_column(connection, postgres, table, column, definition):
    if postgres:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {definition}")
    else:
        existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def apply_v2(connection, postgres):
    timestamp = utc_now()
    schema = V2_SCHEMA.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY") if postgres else V2_SCHEMA
    if postgres:
        connection.execute(schema)
    else:
        connection.executescript(schema)
    for column, definition in (("documents_status", "TEXT NOT NULL DEFAULT 'unknown'"), ("documents_ready_at", "TEXT NOT NULL DEFAULT ''"), ("branch_id", "INTEGER REFERENCES branches(id) ON DELETE SET NULL")):
        add_column(connection, postgres, "students", column, definition)
    for column, definition in (
        ("active", "INTEGER NOT NULL DEFAULT 1"), ("pipeline_stage", "TEXT NOT NULL DEFAULT 'unknown'"),
        ("faculty", "TEXT NOT NULL DEFAULT ''"), ("track", "TEXT NOT NULL DEFAULT ''"),
        ("registration_start_at", "TEXT NOT NULL DEFAULT ''"), ("application_fee", "NUMERIC"),
        ("contract_amount", "NUMERIC"), ("payment_due_at", "TEXT NOT NULL DEFAULT ''"),
        ("interview_timezone", "TEXT NOT NULL DEFAULT 'Asia/Tashkent'"), ("note", "TEXT NOT NULL DEFAULT ''"),
    ):
        add_column(connection, postgres, "student_applications", column, definition)
    duplicates = connection.execute("SELECT lead_id,COUNT(*) AS count FROM students WHERE lead_id IS NOT NULL GROUP BY lead_id HAVING COUNT(*) > 1").fetchall()
    if duplicates:
        raise RuntimeError("student_pipeline_v2: lead_id dublikatlari avval hal qilinishi kerak")
    for application in connection.execute("SELECT * FROM student_applications").fetchall():
        stage = "unknown"
        if application["admission_status"] == "accepted":
            stage = "accepted"
        elif application["admission_status"] == "rejected":
            stage = "rejected"
        elif application["admission_status"] == "waiting":
            stage = "waiting_result"
        elif application["interview_status"] == "scheduled":
            stage = "interview_scheduled"
        elif application["document_send_status"] == "delivered":
            stage = "documents_delivered"
        elif application["document_send_status"] in ("sent", "posted"):
            stage = "documents_sent"
        elif application["registration_status"] == "registration_completed":
            stage = "registered"
        elif application["registration_status"] == "registration_required":
            stage = "registration_required"
        connection.execute("UPDATE student_applications SET pipeline_stage = ? WHERE id = ?", (stage, application["id"]))
    for statement in V2_INDEXES:
        connection.execute(statement)
    connection.execute("INSERT INTO schema_migrations(name,applied_at) VALUES (?,?) ON CONFLICT(name) DO NOTHING", (V2_MIGRATION_NAME, timestamp))
    return timestamp


def apply_student_schema(database):
    applied = []
    with database.connect() as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
        if not connection.execute("SELECT 1 FROM schema_migrations WHERE name = ?", (MIGRATION_NAME,)).fetchone():
            schema = SCHEMA
            if database.postgres:
                schema = schema.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")
                connection.execute(schema)
                for statement in INDEXES:
                    connection.execute(statement)
            else:
                connection.executescript(schema + "\n" + "\n".join(f"{statement};" for statement in INDEXES))
            connection.execute("INSERT INTO schema_migrations(name,applied_at) VALUES (?,?) ON CONFLICT(name) DO NOTHING", (MIGRATION_NAME, utc_now()))
            applied.append(MIGRATION_NAME)
        if not connection.execute("SELECT 1 FROM schema_migrations WHERE name = ?", (V2_MIGRATION_NAME,)).fetchone():
            apply_v2(connection, database.postgres)
            applied.append(V2_MIGRATION_NAME)
        if not connection.execute("SELECT 1 FROM schema_migrations WHERE name = ?", (V3_MIGRATION_NAME,)).fetchone():
            connection.execute("UPDATE students SET degree = '' WHERE degree = full_name AND id IN (SELECT student_id FROM student_source_links WHERE sheet_name = 'DAEWON')")
            connection.execute("INSERT INTO schema_migrations(name,applied_at) VALUES (?,?) ON CONFLICT(name) DO NOTHING", (V3_MIGRATION_NAME, utc_now()))
            applied.append(V3_MIGRATION_NAME)
    return {"applied": bool(applied), "migrations": applied, "tables": [*STUDENT_TABLES, "branches", "universities", "student_notifications"]}
