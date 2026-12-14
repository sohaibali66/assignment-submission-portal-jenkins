import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "submissions.db"


def get_db_connection(db_path=None):
    connection = sqlite3.connect(db_path or str(DB_PATH))
    connection.row_factory = sqlite3.Row
    return connection


def init_db(db_path=None):
    connection = get_db_connection(db_path)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            registration_number TEXT NOT NULL,
            assignment_title TEXT NOT NULL,
            submission_url TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.commit()
    connection.close()


def save_submission(student_name, registration_number, assignment_title, submission_url, db_path=None):
    connection = get_db_connection(db_path)
    try:
        cursor = connection.execute(
            """
            INSERT INTO submissions (student_name, registration_number, assignment_title, submission_url)
            VALUES (?, ?, ?, ?)
            """,
            (student_name.strip(), registration_number.strip(), assignment_title.strip(), submission_url.strip()),
        )
        connection.commit()
        return {"success": True, "id": cursor.lastrowid}
    finally:
        connection.close()


def list_submissions(db_path=None):
    connection = get_db_connection(db_path)
    try:
        rows = connection.execute(
            """
            SELECT student_name, registration_number, assignment_title, submission_url, created_at
            FROM submissions
            ORDER BY created_at DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()
