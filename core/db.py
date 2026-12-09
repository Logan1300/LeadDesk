"""SQLite storage for LeadDesk. Everything lives in one local file: data/leaddesk.db"""
import json
import os
import sqlite3
import threading
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.environ.get("LEADDESK_DB", os.path.join(DATA_DIR, "leaddesk.db"))

_local = threading.local()
_write_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    contact_person TEXT, designation TEXT,
    phone TEXT, phone2 TEXT, phone_type TEXT,
    email TEXT, email2 TEXT, email_status TEXT DEFAULT 'unknown',
    website TEXT, domain TEXT, whatsapp TEXT,
    address TEXT, city TEXT, state TEXT, pincode TEXT,
    gstin TEXT, category TEXT, segment TEXT,
    source TEXT, sources TEXT DEFAULT '[]', source_url TEXT, search_keyword TEXT,
    rating REAL, reviews INTEGER,
    description TEXT, site_text TEXT, keywords_hit TEXT DEFAULT '[]',
    signals TEXT DEFAULT '{}', socials TEXT DEFAULT '{}',
    stage TEXT DEFAULT 'New', tags TEXT DEFAULT '',
    deal_value REAL, monthly_volume_kg REAL, product_interest TEXT, price_quoted TEXT,
    lost_reason TEXT,
    score INTEGER DEFAULT 0, grade TEXT DEFAULT 'D', fit_score INTEGER DEFAULT 0,
    reach_score INTEGER DEFAULT 0, engagement_score INTEGER DEFAULT 0,
    score_breakdown TEXT DEFAULT '[]',
    do_not_contact INTEGER DEFAULT 0, starred INTEGER DEFAULT 0,
    call_attempts INTEGER DEFAULT 0,
    last_contacted_at TEXT, next_followup_at TEXT, enriched_at TEXT,
    notes TEXT,
    created_at TEXT, updated_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_leads_stage ON leads(stage);
CREATE INDEX IF NOT EXISTS ix_leads_score ON leads(score);
CREATE INDEX IF NOT EXISTS ix_leads_phone ON leads(phone);
CREATE INDEX IF NOT EXISTS ix_leads_email ON leads(email);
CREATE INDEX IF NOT EXISTS ix_leads_domain ON leads(domain);
CREATE INDEX IF NOT EXISTS ix_leads_city ON leads(city);

CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER NOT NULL,
    type TEXT NOT NULL,          -- call, email, whatsapp, note, meeting, sample, stage, system, reply
    outcome TEXT, subject TEXT, body TEXT,
    meta TEXT DEFAULT '{}',
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_act_lead ON activities(lead_id);
CREATE INDEX IF NOT EXISTS ix_act_type ON activities(type, created_at);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER,
    title TEXT NOT NULL, type TEXT DEFAULT 'call',
    due_at TEXT, done INTEGER DEFAULT 0, done_at TEXT,
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_tasks_due ON tasks(done, due_at);

CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, channel TEXT DEFAULT 'email',   -- email, whatsapp, call_script
    segment TEXT DEFAULT '', subject TEXT, body TEXT,
    created_at TEXT, updated_at TEXT
);

CREATE TABLE IF NOT EXISTS sequences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, active INTEGER DEFAULT 1,
    steps TEXT DEFAULT '[]',     -- [{"day": 0, "template_id": 1}, ...]
    use_segment_templates INTEGER DEFAULT 1,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sequence_id INTEGER NOT NULL, lead_id INTEGER NOT NULL,
    step_index INTEGER DEFAULT 0, next_send_at TEXT,
    status TEXT DEFAULT 'active', -- active, completed, stopped, replied, bounced, unsubscribed, error
    last_sent_at TEXT, thread_message_id TEXT, last_subject TEXT,
    created_at TEXT,
    UNIQUE(sequence_id, lead_id)
);

CREATE TABLE IF NOT EXISTS email_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER, enrollment_id INTEGER,
    to_addr TEXT, subject TEXT, body TEXT, message_id TEXT,
    status TEXT, error TEXT, sent_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_email_sent ON email_log(sent_at);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT, params TEXT DEFAULT '{}',
    status TEXT DEFAULT 'queued',  -- queued, running, paused, done, error, cancelled
    progress INTEGER DEFAULT 0, total INTEGER DEFAULT 0,
    found INTEGER DEFAULT 0, added INTEGER DEFAULT 0, merged INTEGER DEFAULT 0,
    message TEXT, log TEXT DEFAULT '',
    created_at TEXT, started_at TEXT, finished_at TEXT
);

CREATE TABLE IF NOT EXISTS keywords (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL UNIQUE, segment TEXT, priority INTEGER DEFAULT 2,
    active INTEGER DEFAULT 1, last_run_at TEXT
);

CREATE TABLE IF NOT EXISTS searches_done (
    source TEXT, keyword TEXT, city TEXT, ran_at TEXT, results INTEGER,
    PRIMARY KEY(source, keyword, city)
);

CREATE TABLE IF NOT EXISTS cities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,            -- what is typed into the search, e.g. "Southall, London"
    city TEXT, region TEXT, country TEXT DEFAULT 'India',
    tier INTEGER DEFAULT 2, active INTEGER DEFAULT 1,
    UNIQUE(name, country)
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT
);

-- phone app (v4)
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT, token_hash TEXT UNIQUE,          -- only a SHA-256 hash of the phone's key is stored
    created_at TEXT, last_seen_at TEXT, last_ip TEXT, last_country TEXT, user_agent TEXT,
    push_sub TEXT, prefs TEXT DEFAULT '{}', revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS remote_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT, device_id INTEGER, ip TEXT, country TEXT, method TEXT, path TEXT, status INTEGER, note TEXT, who TEXT
);
CREATE INDEX IF NOT EXISTS ix_remote_log_at ON remote_log(at);
CREATE TABLE IF NOT EXISTS remote_requests (
    rid TEXT PRIMARY KEY, device_id INTEGER, at TEXT, status INTEGER, body TEXT
);
CREATE TABLE IF NOT EXISTS seen_places (           -- Google Maps places already in the list: not opened again
    place TEXT PRIMARY KEY, lead_id INTEGER, at TEXT
);
CREATE TABLE IF NOT EXISTS lead_jobs (             -- which search session found each lead (new) or found it again
    lead_id INTEGER, job_id INTEGER, how TEXT, at TEXT, PRIMARY KEY (lead_id, job_id)
);
CREATE INDEX IF NOT EXISTS ix_lead_jobs_job ON lead_jobs(job_id);
CREATE TABLE IF NOT EXISTS sheets (                -- printed call sheets, so results can be typed back in
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, caller TEXT DEFAULT '', kind TEXT DEFAULT '',
    fmt TEXT DEFAULT '', lang TEXT DEFAULT '', lead_ids TEXT DEFAULT '[]', entered_at TEXT
);
CREATE TABLE IF NOT EXISTS presets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, params TEXT DEFAULT '{}',
    days TEXT DEFAULT '', time TEXT DEFAULT '', active INTEGER DEFAULT 0,   -- auto-pilot schedule
    last_run_at TEXT, created_at TEXT
);
"""


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def conn():
    c = getattr(_local, "conn", None)
    if c is None:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        _local.conn = c
    return c


# columns added after the first release — added to existing databases automatically
MIGRATIONS = {
    "leads": [("country", "TEXT"), ("ratings", "TEXT DEFAULT '{}'"), ("rep_score", "INTEGER DEFAULT 0"),
              ("crosschecked_at", "TEXT"), ("plan_status", "TEXT DEFAULT ''"),
              ("plan_grade", "TEXT"), ("plan_started_at", "TEXT"), ("weekly_off", "INTEGER"),
              ("first_job_id", "INTEGER"), ("relevant", "INTEGER"), ("relevance", "TEXT")],
    "keywords": [("market", "TEXT DEFAULT 'india'")],
    "templates": [("market", "TEXT DEFAULT ''")],
}


def init_db():
    with _write_lock:
        c = conn()
        c.executescript(SCHEMA)
        for table, cols in MIGRATIONS.items():
            have = {r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()}
            for col, decl in cols:
                if col not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
        c.execute("CREATE INDEX IF NOT EXISTS ix_leads_country ON leads(country)")
        c.commit()


def q(sql, args=(), one=False):
    cur = conn().execute(sql, args)
    rows = cur.fetchall()
    if one:
        return dict(rows[0]) if rows else None
    return [dict(r) for r in rows]


def x(sql, args=()):
    with _write_lock:
        c = conn()
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid


def xmany(sql, seq):
    with _write_lock:
        c = conn()
        c.executemany(sql, seq)
        c.commit()


def insert(table, data):
    keys = list(data.keys())
    sql = f"INSERT INTO {table} ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})"
    return x(sql, [data[k] for k in keys])


def update(table, row_id, data):
    if not data:
        return
    keys = list(data.keys())
    sql = f"UPDATE {table} SET {','.join(k + '=?' for k in keys)} WHERE id=?"
    x(sql, [data[k] for k in keys] + [row_id])


# ---------------- settings ----------------
def get_setting(key, default=None):
    r = q("SELECT value FROM settings WHERE key=?", (key,), one=True)
    if not r:
        return default
    try:
        return json.loads(r["value"])
    except Exception:
        return r["value"]


def set_setting(key, value):
    x("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
      (key, json.dumps(value)))


def log_activity(lead_id, type_, outcome=None, subject=None, body=None, meta=None, when=None):
    return insert("activities", {
        "lead_id": lead_id, "type": type_, "outcome": outcome, "subject": subject,
        "body": body, "meta": json.dumps(meta or {}), "created_at": when or now(),
    })
