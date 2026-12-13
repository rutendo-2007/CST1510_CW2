"""
tests/test_project.py - Week 12: automatic checks that need no internet and no API key.

Run them from the CST1510_CW2 folder:  python -m pytest
"""

import pandas as pd

from app_model.ai import ask_ai, build_data_summary
from app_model.db import connect_database
from app_model.records import (
    add_record,
    count_records,
    delete_record,
    get_all_records,
    search_records,
    update_record,
)
from app_model.schema import SECURITY_QUESTIONS, create_user_table
from app_model.users import ensure_auth_tables_and_columns, login_user, register_user

TEST_PW = "TestPassword2026!"


def make_db(tmp_path):
    """A fresh, empty database in a temporary folder for each test."""
    conn = connect_database(tmp_path / "test.db")
    create_user_table(conn)
    ensure_auth_tables_and_columns(conn)
    return conn


def make_records(tmp_path):
    conn = make_db(tmp_path)
    pd.DataFrame({"name": ["a", "b"], "score": [1.0, 2.0]}).to_sql("records", conn, index=False)
    return conn


def register_test_user(conn, username="anna", password=TEST_PW, confirm_password=None):
    if confirm_password is None:
        confirm_password = password
    return register_user(
        conn,
        first_name="Anna",
        surname="Smith",
        username=username,
        password=password,
        confirm_password=confirm_password,
        security_question=SECURITY_QUESTIONS[0],
        security_answer="London",
    )


def get_stored_password_hash(conn, username):
    row = conn.execute(
        "SELECT password_hash FROM users WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    return row[0] if row else ""


# ---- users ---------------

def test_register_then_login(tmp_path):
    conn = make_db(tmp_path)
    assert register_test_user(conn, "anna")[0] is True
    assert login_user(conn, "anna", TEST_PW)[0] is True


def test_wrong_password_is_refused(tmp_path):
    conn = make_db(tmp_path)
    register_test_user(conn, "anna")
    assert login_user(conn, "anna", "NotThePassword1!")[0] is False


def test_duplicate_username_is_refused(tmp_path):
    conn = make_db(tmp_path)
    register_test_user(conn, "anna")
    assert register_test_user(conn, "ANNA")[0] is False


def test_password_is_not_stored_as_plain_text(tmp_path):
    conn = make_db(tmp_path)
    register_test_user(conn, "anna", TEST_PW)
    assert TEST_PW not in get_stored_password_hash(conn, "anna")


# ---- data ----------------------------------------------------------------------

def test_add_update_delete(tmp_path):
    conn = make_records(tmp_path)
    add_record(conn, {"name": "c", "score": 3.0})
    assert count_records(conn) == 3
    update_record(conn, 1, "score", 9.0)
    assert get_all_records(conn).iloc[0]["score"] == 9.0
    delete_record(conn, 1)
    assert count_records(conn) == 2


def test_search_finds_a_known_row(tmp_path):
    conn = make_records(tmp_path)
    assert len(search_records(conn, "name", "a")) == 1


def test_unknown_column_is_blocked(tmp_path):
    conn = make_records(tmp_path)
    try:
        search_records(conn, "score; DROP TABLE records", "x")
        assert False, "should have raised an error"
    except ValueError:
        pass


# ---- AI (no network: a fake client stands in) -----------------------------------

class FakeClient:
    """Pretends to be the AI client and remembers what it was sent."""

    def __init__(self):
        self.sent = None
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.sent = kwargs["messages"]
        message = type("Message", (), {"content": "fake answer"})()
        choice = type("Choice", (), {"message": message})()
        return type("Response", (), {"choices": [choice]})()


def test_summary_mentions_rows_and_columns():
    text = build_data_summary(pd.DataFrame({"x": [1, 2, 3]}))
    assert "3 rows" in text and "x" in text


def test_summary_counts_the_categories():
    text = build_data_summary(pd.DataFrame({"kind": ["cat", "cat", "dog"]}))
    assert "cat: 2" in text and "dog: 1" in text


def test_ask_ai_sends_the_question_and_returns_the_answer():
    client = FakeClient()
    answer = ask_ai("How many rows?", pd.DataFrame({"x": [1, 2]}), client=client)
    assert answer == "fake answer"
    assert client.sent[-1] == {"role": "user", "content": "How many rows?"}


def test_ask_ai_without_a_key_does_not_crash():
    assert "No API key" in ask_ai("hi", pd.DataFrame({"x": [1]}))