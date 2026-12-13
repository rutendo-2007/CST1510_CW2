"""
users.py - Week 10: everything about users, now stored in the database.

generate_hash and is_valid_hash are the Week 9 functions.
register_user and login_user  return (True or False, message).
"""

from datetime import datetime, timedelta
import re
import sqlite3

import bcrypt
import pyotp

from app_model.schema import SECURITY_QUESTIONS

PASSWORD_REGEX = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$")
PASSWORD_REQUIREMENT_MSG = (
    "Password must be at least 8 characters and include an uppercase letter, "
    "a lowercase letter, a special character and a number :)."
)
LOCK_AFTER_ATTEMPTS = 3
LOCK_DURATION_MINUTES = 10


def is_strong_password(password):
    """True if password matches the required regex rule."""
    if not isinstance(password, str):
        return False
    return bool(PASSWORD_REGEX.match(password))


# ---- passwords from week 9 ------------


def generate_hash(password):
    """Turn a password into a bcrypt hash (returned as text)."""
  
    byte_password = password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(byte_password, salt)
    return hashed.decode("utf-8")


def is_valid_hash(password, hashed):
    """True if the password matches the stored hash."""
    if not hashed:
        return False
    byte_password = password.encode("utf-8")
    byte_hashed = hashed.encode("utf-8")
   
    
    return bcrypt.checkpw(byte_password, byte_hashed)#     == not used here because the salt is different each time)


# ---- OTP helpers (pyotp) -----------------------------------------------


def make_otp_secret():
    """Generate a secret key for pyotp."""
    return pyotp.random_base32()


def verify_otp(secret, code):
    """True if the 6-digit OTP code matches the secret."""
    if not secret or not code:
        return False
    return pyotp.TOTP(secret).verify(code.strip(), valid_window=1)


# ---- SQL: create, read, update, delete -------------------------------------


def ensure_auth_tables_and_columns(conn):
    """Ensure extra user lock columns and login_history table exist."""
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS login_history (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            username       TEXT NOT NULL,
            role_attempted TEXT NOT NULL,
            status         TEXT NOT NULL,
            details        TEXT,
            logged_at      TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    existing_cols = {
        row[1] for row in cur.execute("PRAGMA table_info(users)").fetchall()
    }
    alter_statements = [
        ("failed_attempts", "ALTER TABLE users ADD COLUMN failed_attempts INTEGER DEFAULT 0"),
        ("locked_until", "ALTER TABLE users ADD COLUMN locked_until TEXT"),
        ("otp_secret", "ALTER TABLE users ADD COLUMN otp_secret TEXT"),
    ]
    for col_name, sql in alter_statements:
        if col_name not in existing_cols:
            cur.execute(sql)
    conn.commit()


def record_login_attempt(conn, username, role_attempted, status, details=""):
    """INSERT one login attempt record into login_history."""
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO login_history (username, role_attempted, status, details)
        VALUES (?, ?, ?, ?)
        """,
        ((username or "").strip(), role_attempted, status, details),
    )
    conn.commit()


def get_login_history(conn, limit=100):
    """SELECT recent login history rows for admin view."""
    cur = conn.cursor()
    return cur.execute(
        """
        SELECT id, username, role_attempted, status, details, logged_at
        FROM login_history
        ORDER BY id DESC
        LIMIT ?
        """,
        (int(limit),),
    ).fetchall()


def add_user(
    conn,
    first_name,
    surname,
    username,
    password_hash,
    security_question,
    security_answer_hash,
    otp_secret=None,
    role="user",
):
    """INSERT one user. Raises sqlite3.IntegrityError if the username is taken."""
    ensure_auth_tables_and_columns(conn)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO users (
            first_name,
            surname,
            username,
            password_hash,
            role,
            security_question,
            security_answer_hash,
            otp_secret,
            failed_attempts,
            locked_until
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, NULL)
        """,
        (
            first_name,
            surname,
            username,
            password_hash,
            role,
            security_question,
            security_answer_hash,
            otp_secret,
        ),
    )
    conn.commit()


def get_user(conn, username):
    """SELECT one user row by username, or None."""
    ensure_auth_tables_and_columns(conn)
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM users WHERE username = ? COLLATE NOCASE",
        ((username or "").strip(),),
    )
    return cur.fetchone()


def get_user_by_username_col(conn, username):
    """Helper returning row_dict for clean column lookup."""
    user = get_user(conn, username)
    if user is None:
        return None
    cols = [d[0] for d in conn.execute("SELECT * FROM users LIMIT 0").description]
    return dict(zip(cols, user))


def get_locked_users(conn):
    """SELECT users currently locked with their unlock time."""
    ensure_auth_tables_and_columns(conn)
    now_iso = datetime.now().isoformat(timespec="seconds")
    cur = conn.cursor()
    return cur.execute(
        """
        SELECT username, first_name, surname, failed_attempts, locked_until
        FROM users
        WHERE locked_until IS NOT NULL AND locked_until > ?
        ORDER BY locked_until ASC
        """,
        (now_iso,),
    ).fetchall()


def unlock_user_account(conn, username):
    """Reset failed attempts and clear lock for a user."""
    ensure_auth_tables_and_columns(conn)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET failed_attempts = 0, locked_until = NULL
        WHERE username = ? COLLATE NOCASE
        """,
        ((username or "").strip(),),
    )
    conn.commit()


def get_all_users(conn):
    """SELECT every user."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM users")
    return cur.fetchall()


def update_role(conn, username, new_role):
    """UPDATE one user's role."""
    cur = conn.cursor()
    cur.execute("UPDATE users SET role = ? WHERE username = ?", (new_role, username))
    conn.commit()


def update_password(conn, username, new_password_hash):
    """UPDATE one user's password hash."""
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET password_hash = ? WHERE username = ?",
        (new_password_hash, username),
    )
    conn.commit()


def delete_user(conn, username):
    """DELETE one user. (Without the WHERE it would delete everybody!)"""
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE username = ?", (username,))
    conn.commit()


# ---- register, log in, and reset password ----------------------------------


def make_default_username(conn):
    """Pick user1, user2, user3 etc if username is left blank."""
    n = 1
    while get_user(conn, f"user{n}") is not None:
        n += 1
    return f"user{n}"


def pick_security_question(selected_question, custom_question=""):
    """Use custom_question if typed, otherwise return selected_question."""
    custom_question = custom_question.strip()
    if custom_question:
        return custom_question
    return selected_question.strip()


def register_user(
    conn,
    first_name,
    surname,
    username,
    password,
    confirm_password,
    security_question,
    security_answer,
    custom_question="",
    use_otp=False,
):
    """Add a new user. Returns (True or False, message)."""
    ensure_auth_tables_and_columns(conn)
    first_name = first_name.strip()
    surname = surname.strip()
    username = username.strip()
    question = pick_security_question(security_question, custom_question)
    clean_answer = security_answer.strip()
    normalized_answer = clean_answer.lower()

    if not first_name or not surname:
        return False, "First name and surname are required."
    if username == "":
        username = make_default_username(conn)
    elif " " in username:
        return False, "Username cannot contain spaces."
    if not is_strong_password(password):
        return False, PASSWORD_REQUIREMENT_MSG
    if password != confirm_password:
        return False, "Passwords do not match."
    if not question:
        return False, "Please pick or write a security question."
    if not clean_answer:
        return False, "Please enter an answer for your security question."
    if normalized_answer == password.strip().lower():
        return False, "Security answer cannot be the same as your password."

    secret = make_otp_secret() if use_otp else None

    try:
        add_user(
            conn,
            first_name,
            surname,
            username,
            generate_hash(password),
            question,
            generate_hash(normalized_answer),
            otp_secret=secret,
        )
    except sqlite3.IntegrityError:          # the UNIQUE rule on username
        return False, "That username is already taken."
    return True, f"Registered as {username}. You can log in now."


def login_user(conn, username, password, otp_code=None, role_attempted="user"):
    """Check credentials, enforce 3-attempt/10-min lock, verify OTP if set, and log attempt."""
    ensure_auth_tables_and_columns(conn)
    rec = get_user_by_username_col(conn, username)
    clean_user = (username or "").strip()

    if rec is None:
        record_login_attempt(conn, clean_user, role_attempted, "failed", "Unknown user")
        return False, "Wrong username or password.", None

    acct_username = rec["username"]
    now = datetime.now()
    locked_until_str = rec.get("locked_until")
    if locked_until_str:
        locked_until_dt = datetime.fromisoformat(locked_until_str)
        if locked_until_dt > now:
            unlock_display = locked_until_dt.strftime("%Y-%m-%d %H:%M:%S")
            record_login_attempt(conn, acct_username, role_attempted, "locked", f"Locked until {unlock_display}")
            return False, f"Account is locked until {unlock_display}.", None
        unlock_user_account(conn, acct_username)

    if not is_valid_hash(password, rec.get("password_hash")):
        attempts = int(rec.get("failed_attempts") or 0) + 1
        cur = conn.cursor()
        if attempts >= LOCK_AFTER_ATTEMPTS:
            unlock_dt = now + timedelta(minutes=LOCK_DURATION_MINUTES)
            unlock_str = unlock_dt.isoformat(timespec="seconds")
            cur.execute(
                """
                UPDATE users
                SET failed_attempts = ?, locked_until = ?
                WHERE username = ? COLLATE NOCASE
                """,
                (attempts, unlock_str, acct_username),
            )
            conn.commit()
            record_login_attempt(
                conn,
                acct_username,
                role_attempted,
                "locked",
                f"Locked for {LOCK_DURATION_MINUTES} mins until {unlock_dt.strftime('%Y-%m-%d %H:%M:%S')}",
            )
            return (
                False,
                f"Too many failed attempts. Account locked until {unlock_dt.strftime('%Y-%m-%d %H:%M:%S')}.",
                None,
            )
        cur.execute(
            """
            UPDATE users
            SET failed_attempts = ?
            WHERE username = ? COLLATE NOCASE
            """,
            (attempts, acct_username),
        )
        conn.commit()
        record_login_attempt(
            conn,
            acct_username,
            role_attempted,
            "failed",
            f"Attempt {attempts}/{LOCK_AFTER_ATTEMPTS}",
        )
        return False, "Wrong username or password.", None

    secret = rec.get("otp_secret")
    if secret:
        if not verify_otp(secret, otp_code):
            record_login_attempt(conn, acct_username, role_attempted, "failed", "Invalid or missing OTP")
            return False, "Invalid or expired OTP code.", None

    unlock_user_account(conn, acct_username)
    record_login_attempt(conn, acct_username, role_attempted, "success", "Signed in")
    return True, f"Hello, {acct_username}!", acct_username


def reset_password_with_security(conn, username, security_answer, new_password, confirm_new_password):
    """Check the security answer and update the password. Returns (True or False, message)."""
    user = get_user(conn, username)
    
    if user is None or not is_valid_hash(security_answer.strip().lower(), user[7]):
        return False, "Security answer does not match."
    if not is_strong_password(new_password):
        return False, PASSWORD_REQUIREMENT_MSG
    if new_password != confirm_new_password:
        return False, "New passwords do not match."
    update_password(conn, user[3], generate_hash(new_password))
    return True, "Password updated. You can log in now."