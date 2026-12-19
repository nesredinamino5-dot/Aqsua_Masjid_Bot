import sqlite3
import os
from datetime import datetime, timezone, timedelta

ETHIOPIA_TZ = timezone(timedelta(hours=3))


def get_ethiopia_now():
    """Return current datetime in Ethiopian Local Time (UTC+3 / East Africa Time)."""
    return datetime.now(ETHIOPIA_TZ)

DATABASE_PATH = os.path.join(
    os.path.dirname(__file__),
    "database",
    "aqsua.db"
)


def get_connection():
    """Create and return a connection to the SQLite database."""
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    """Create all required database tables and perform migrations if needed."""
    conn = get_connection()
    cursor = conn.cursor()

    # Students table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            department TEXT DEFAULT '',
            year TEXT DEFAULT '',
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1
        )
    """)

    # Monthly payments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            month INTEGER NOT NULL,
            year INTEGER NOT NULL,
            amount REAL NOT NULL,
            screenshot_file_id TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            rejection_reason TEXT,
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            reviewed_at TIMESTAMP,
            reviewed_by INTEGER,
            FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    # Ensure rejection_reason column exists in payments table for existing DBs
    cursor.execute("PRAGMA table_info(payments)")
    columns = [row[1] for row in cursor.fetchall()]
    if "rejection_reason" not in columns:
        cursor.execute("ALTER TABLE payments ADD COLUMN rejection_reason TEXT")

    # Bot settings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        )
    """)

    # Default settings
    default_settings = {
        "cbe_account": "1000626029373",
        "boa_account": "187945704",
        "account_name": "ጀሚል ሮባ እና አብዱልሀሚድ ሁሴን",
        "bank_name": "የኢትዮጵያ ንግድ ባንክ (CBE) / አቢሲኒያ ባንክ (BOA)",
        "account_number": "CBE: 1000626029373 | BOA: 187945704",
        "telebirr": "0911223344",
        "monthly_amount": "100",
        "instructions": "እባክዎ ክፍያ ሲፈጽሙ በምክንያት ቦታ ስምዎን ይፃፉ እና ደረሰኙን ወይም ስክሪንሾቱን በቦቱ ይላኩ።",
        "main_channel_link": "https://t.me/wru_selefy_official_chanel",
        "donation_group_link": "https://t.me/WRU_Selefy_Students",
        "market_group_link": "https://t.me/Alaqsoawrustudentsmarketcenter",
        "academic_group_link": "https://t.me/wruacademic"
    }

    for key, val in default_settings.items():
        cursor.execute("""
            INSERT INTO settings (setting_key, setting_value)
            VALUES (?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
        """, (key, val))

    conn.commit()
    conn.close()
    print("Aqsua Masjid database initialized successfully!")


# --- Student Operations ---

def add_student(telegram_id: int, full_name: str, phone: str, department: str = "", year: str = ""):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO students (telegram_id, full_name, phone, department, year, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
        ON CONFLICT(telegram_id) DO UPDATE SET
            full_name = excluded.full_name,
            phone = excluded.phone,
            department = excluded.department,
            year = excluded.year,
            is_active = 1
    """, (telegram_id, full_name, phone, department, year))
    conn.commit()
    student_id = cursor.lastrowid
    conn.close()
    return student_id


def get_student_by_telegram_id(telegram_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    row = cursor.execute("SELECT * FROM students WHERE telegram_id = ?", (telegram_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_student_by_id(student_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    row = cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_students(active_only: bool = True):
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT * FROM students WHERE is_active = 1 ORDER BY full_name ASC" if active_only else "SELECT * FROM students ORDER BY full_name ASC"
    rows = cursor.execute(query).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_students():
    conn = get_connection()
    cursor = conn.cursor()
    total = cursor.execute("SELECT COUNT(*) FROM students WHERE is_active = 1").fetchone()[0]
    conn.close()
    return total


# --- Payment Operations ---

def submit_payment(student_id: int, month: int, year: int, amount: float, screenshot_file_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    # Check if there is existing payment for this month/year
    existing = cursor.execute(
        "SELECT id, status FROM payments WHERE student_id = ? AND month = ? AND year = ?",
        (student_id, month, year)
    ).fetchone()

    if existing:
        payment_id = existing["id"]
        cursor.execute("""
            UPDATE payments
            SET amount = ?, screenshot_file_id = ?, status = 'pending', rejection_reason = NULL, submitted_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (amount, screenshot_file_id, payment_id))
    else:
        cursor.execute("""
            INSERT INTO payments (student_id, month, year, amount, screenshot_file_id, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
        """, (student_id, month, year, amount, screenshot_file_id))
        payment_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return payment_id


def get_pending_payments():
    conn = get_connection()
    cursor = conn.cursor()
    rows = cursor.execute("""
        SELECT p.*, s.full_name, s.phone, s.telegram_id, s.department, s.year as student_year
        FROM payments p
        JOIN students s ON p.student_id = s.id
        WHERE p.status = 'pending'
        ORDER BY p.submitted_at ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_payment_by_id(payment_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    row = cursor.execute("""
        SELECT p.*, s.full_name, s.phone, s.telegram_id, s.department, s.year as student_year
        FROM payments p
        JOIN students s ON p.student_id = s.id
        WHERE p.id = ?
    """, (payment_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_payment_status(payment_id: int, status: str, reviewed_by: int, rejection_reason: str = None):
    conn = get_connection()
    cursor = conn.cursor()
    now = get_ethiopia_now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        UPDATE payments
        SET status = ?, reviewed_by = ?, reviewed_at = ?, rejection_reason = ?
        WHERE id = ?
    """, (status, reviewed_by, now, rejection_reason, payment_id))
    conn.commit()
    conn.close()


def get_student_payments(student_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    rows = cursor.execute("""
        SELECT * FROM payments
        WHERE student_id = ?
        ORDER BY year DESC, month DESC, submitted_at DESC
    """, (student_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_unpaid_students_for_month(month: int, year: int):
    conn = get_connection()
    cursor = conn.cursor()
    rows = cursor.execute("""
        SELECT s.* FROM students s
        WHERE s.is_active = 1 AND s.id NOT IN (
            SELECT student_id FROM payments
            WHERE month = ? AND year = ? AND status IN ('approved', 'pending')
        )
    """, (month, year)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_payment_stats(month: int = None, year: int = None):
    conn = get_connection()
    cursor = conn.cursor()

    if month and year:
        total_collected = cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE status = 'approved' AND month = ? AND year = ?",
            (month, year)
        ).fetchone()[0]
        approved_count = cursor.execute(
            "SELECT COUNT(*) FROM payments WHERE status = 'approved' AND month = ? AND year = ?",
            (month, year)
        ).fetchone()[0]
        pending_count = cursor.execute(
            "SELECT COUNT(*) FROM payments WHERE status = 'pending' AND month = ? AND year = ?",
            (month, year)
        ).fetchone()[0]
    else:
        total_collected = cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE status = 'approved'"
        ).fetchone()[0]
        approved_count = cursor.execute(
            "SELECT COUNT(*) FROM payments WHERE status = 'approved'"
        ).fetchone()[0]
        pending_count = cursor.execute(
            "SELECT COUNT(*) FROM payments WHERE status = 'pending'"
        ).fetchone()[0]

    conn.close()
    return {
        "total_collected": total_collected,
        "approved_count": approved_count,
        "pending_count": pending_count
    }


# --- Settings Operations ---

def get_setting(key: str, default: str = None) -> str:
    conn = get_connection()
    cursor = conn.cursor()
    row = cursor.execute("SELECT setting_value FROM settings WHERE setting_key = ?", (key,)).fetchone()
    conn.close()
    return row["setting_value"] if row else default


def set_setting(key: str, value: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO settings (setting_key, setting_value)
        VALUES (?, ?)
        ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
    """, (key, value))
    conn.commit()
    conn.close()


def get_all_settings():
    conn = get_connection()
    cursor = conn.cursor()
    rows = cursor.execute("SELECT * FROM settings").fetchall()
    conn.close()
    return {row["setting_key"]: row["setting_value"] for row in rows}
