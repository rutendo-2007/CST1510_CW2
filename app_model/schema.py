"""
schema.py - Week 10: create the tables.
"""

SECURITY_QUESTIONS = [
    "Which city were you born in?",
    "Which city did your parents meet?",
    "What's your favorite food?",
]


def create_user_table(conn):
    """Create the users table if it is not there yet."""
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id                   INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name           TEXT NOT NULL,
            surname              TEXT NOT NULL,
            username             TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash        TEXT NOT NULL,
            role                 TEXT DEFAULT 'user',
            security_question    TEXT NOT NULL,
            security_answer_hash TEXT NOT NULL,
            otp_secret           TEXT
        )
    """)
    conn.commit()