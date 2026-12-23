import sqlite3
from datetime import date, timedelta, datetime
from config import MAX_PER_DAY, MAX_PER_USER, TRAINING_WEEKDAYS

DB_FILE = "training_bot.db"


def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            full_name TEXT,
            training_date TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def get_upcoming_dates(weeks: int = 4):
    dates = []
    today = date.today()
    for day_offset in range(0, weeks * 7 + 1):
        current = today + timedelta(days=day_offset)
        if current.weekday() in TRAINING_WEEKDAYS:
            dates.append(current)
    return dates


def count_for_date(training_date: str) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM enrollments WHERE training_date = ?",
        (training_date,),
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count


def user_count_for_date(user_id: int, training_date: str) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM enrollments WHERE user_id = ? AND training_date = ?",
        (user_id, training_date),
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count


def enroll_user(user_id, username, full_name, training_date):
    """Возвращает (ok, reason)."""
    if count_for_date(training_date) >= MAX_PER_DAY:
        return False, "day_full"

    if user_count_for_date(user_id, training_date) >= MAX_PER_USER:
        return False, "user_limit"

    if training_date < str(date.today()):
        return False, "past"

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM enrollments WHERE user_id = ? AND training_date = ?",
        (user_id, training_date),
    )
    if cursor.fetchone():
        conn.close()
        return False, "already"

    cursor.execute(
        """INSERT INTO enrollments
           (user_id, username, full_name, training_date, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (user_id, username, full_name, training_date,
         datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()
    return True, "ok"


def cancel_enrollment(record_id: int) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM enrollments WHERE id = ?", (record_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def get_user_enrollments(user_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM enrollments WHERE user_id = ? ORDER BY training_date ASC",
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_enrollments_by_date(training_date: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM enrollments WHERE training_date = ? ORDER BY id ASC",
        (training_date,),
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_all_enrollments():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM enrollments ORDER BY training_date ASC, id ASC"
    )
    rows = cursor.fetchall()
    conn.close()
    return rows