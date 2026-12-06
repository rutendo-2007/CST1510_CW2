"""
users.py - Week 10: everything about users, now stored in the database.

generate_hash and is_valid_hash are the Week 9 functions, unchanged.
register_user and login_user keep the same shape: they return (True or False, message).
"""

import sqlite3

import bcrypt
import pyotp

from app_model.schema import SECURITY_QUESTIONS


# ---- passwords from week 9 ------------


def generate_hash(password):#comments are the steps involved
    """Turn a password into a bcrypt hash (returned as text)."""
    # 1. bcrypt only works with bytes, so turn the password into bytes
    byte_password = password.encode("utf-8")
    # 2. Make a new random salt that gives a different hash every time to the same password
    salt = bcrypt.gensalt()
    # 3. Hash password + salt together
    hashed = bcrypt.hashpw(byte_password, salt)
    # 4. Turn the hash back to text so we can save it in the database
    return hashed.decode("utf-8")

def is_valid_hash(password, hashed):
    """True if the password matches the stored hash."""
    if not hashed:
        return False
    #  typed password into bytes
    byte_password = password.encode("utf-8")
    # stored hash into bytes
    byte_hashed = hashed.encode("utf-8")
    # checkpw pulls the salt out of the stored hash and then re-hashes the typed
    #    password with that same salt, and returns True/False if they match.
    
    return bcrypt.checkpw(byte_password, byte_hashed)#     == not used here because the salt is different each time)


# ---- OTP helpers (pyotp) -----------------------------------------------


def make_otp_secret():
    """Generate a secret key for pyotp."""
    return pyotp.random_base32()


def verify_otp(secret, code):
    """True if the 6-digit OTP code matches the secret."""
    if not secret or not code:
        return False
    return pyotp.TOTP(secret).verify(code.strip())


# ---- SQL: create, read, update, delete -------------------------------------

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
            otp_secret
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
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
    """SELECT one user row, or None."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username = ?", (username.strip(),))
    return cur.fetchone()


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
    first_name = first_name.strip()
    surname = surname.strip()
    username = username.strip()
    question = pick_security_question(security_question, custom_question)
    security_answer = security_answer.strip().lower()

    if not first_name or not surname:
        return False, "First name and surname are required."
    if username == "":
        username = make_default_username(conn)
    elif " " in username:
        return False, "Username cannot contain spaces."
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    if password != confirm_password:
        return False, "Passwords do not match."
    if not question:
        return False, "Please pick or write a security question."
    if not security_answer:
        return False, "Please enter an answer for your security question."

    otp_secret = make_otp_secret() if use_otp else None

    try:
        add_user(
            conn,
            first_name,
            surname,
            username,
            generate_hash(password),
            question,
            generate_hash(security_answer),
            otp_secret=otp_secret,
        )
    except sqlite3.IntegrityError:          # the UNIQUE rule on username
        return False, "That username is already taken."
    return True, f"Registered as {username}. You can log in now."


def login_user(conn, username, password, otp_code=None):
    """Check a username and password (and OTP if set up). Returns (True or False, message, username_or_None)."""
    user = get_user(conn, username)
    # index 4 is password_hash, index 8 is otp_secret
    if user is not None and is_valid_hash(password, user[4]):
        if user[8] and not verify_otp(user[8], otp_code):
            return False, "Invalid one-time password.", None
        return True, f"Hello, {user[3]}!", user[3]
    return False, "Wrong username or password.", None      # same message for both problems


def reset_password_with_security(conn, username, security_answer, new_password, confirm_new_password):
    """Check the security answer and update the password. Returns (True or False, message)."""
    user = get_user(conn, username)
    # index 3 is username, index 7 is security_answer_hash
    if user is None or not is_valid_hash(security_answer.strip().lower(), user[7]):
        return False, "Security answer does not match."
    if len(new_password) < 8:
        return False, "New password must be at least 8 characters."
    if new_password != confirm_new_password:
        return False, "New passwords do not match."
    update_password(conn, user[3], generate_hash(new_password))
    return True, "Password updated. You can log in now."

    