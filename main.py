"""
main.py - Week 11: the home page. Register and log in here.

Run it:  streamlit run main.py
"""

import time

import pyotp
import streamlit as st

from app_model.db import connect_database
from app_model.records import get_all_records, search_records
from app_model.schema import SECURITY_QUESTIONS, create_user_table
from app_model.session import init_session, log_in, log_out, require_login
from app_model.users import (
    ensure_auth_tables_and_columns,
    get_locked_users,
    get_login_history,
    is_strong_password,
    login_user,
    register_user,
    reset_password_with_security,
    unlock_user_account,
)

ADMIN_CODE = "Cybertek"

st.set_page_config(page_title="Seismic Data App", layout="wide")
init_session()


def create_feedback_table(conn):
    """create feedback table safely alongside users and records"""
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT NOT NULL,
            role       TEXT NOT NULL,
            message    TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()


def add_feedback(conn, username, role, message):
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO feedback (username, role, message) VALUES (?, ?, ?)",
        (username, role, message.strip()),
    )
    conn.commit()


def get_all_feedback(conn):
    """Fetches all feedback from users"""
    cur = conn.cursor()
    return cur.execute(
        "SELECT id, username, role, message, created_at FROM feedback ORDER BY id DESC"
    ).fetchall()


def get_user_feedback(conn, username):
    cur = conn.cursor()
    return cur.execute(
        "SELECT id, message, created_at FROM feedback WHERE username = ? COLLATE NOCASE ORDER BY id DESC",
        (username,),
    ).fetchall()


def get_user_profile(conn, username):
    cur = conn.cursor()
    row = cur.execute(
        "SELECT first_name, surname, role FROM users WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    if row:
        return row[0] or "", row[1] or "", row[2] or "user"
    return "", "", st.session_state.get("role") or "user"


def get_user_otp_secret(conn, username):
    if not username or not username.strip():
        return None
    cur = conn.cursor()
    row = cur.execute(
        "SELECT otp_secret FROM users WHERE username = ? COLLATE NOCASE",
        (username.strip(),),
    ).fetchone()
    return row[0] if row and row[0] else None


@st.fragment(run_every=5)
def show_5s_otp_box(otp_secret):
    try:
        code = pyotp.TOTP(otp_secret).now()
    except Exception:
        st.warning(
            "This account's saved OTP key isn't a valid base32 secret. "
            "Register a new account with Enable OTP checked or reset its otp_secret."
        )
        return

    seconds_left = 5 - (int(time.time()) % 5)
    if seconds_left == 0:
        seconds_left = 5
    st.info(f"OTP is **{code}**  *(refreshes in {seconds_left}s)*")


def render_live_otp_preview(conn, username):
    secret = get_user_otp_secret(conn, username)
    if secret:
        show_5s_otp_box(secret)


def get_initials(first_name, surname, fallback_username=""):
    # first letter of first name + first letter of surname, with username fallback
    first_init = first_name.strip()[:1].upper() if first_name and first_name.strip() else ""
    last_init = surname.strip()[:1].upper() if surname and surname.strip() else ""
    initials = f"{first_init}{last_init}"
    if initials:
        return initials
    return (fallback_username.strip()[:1] or "?").upper()


def get_password_feedback(pw):
    """live check while typing password on registration"""
    if not pw:
        return "empty", "Type a password to see its strength."

    has_upper = any(ch.isupper() for ch in pw)
    has_lower = any(ch.islower() for ch in pw)
    has_digit = any(ch.isdigit() for ch in pw)
    has_symbol = any(not ch.isalnum() for ch in pw)
    variety = sum([has_upper, has_lower, has_digit, has_symbol])

    if not is_strong_password(pw) or variety <= 1:
        return "weak", "Weak :( could guess it with my eyes closed."
    if len(pw) < 10 or variety < 4:
        return "medium", "Yesss, getting stronger! Needs 8+ chars, upper, lower, number, and symbol."
    return "strong", "Very strong!! Even Elon Musk couldn't guess that." 


def get_threat_level(mag):
    """simple tiers so high/elevated quakes stand out"""
    if mag >= 5.5:
        return "High"
    if mag >= 4.0:
        return "Elevated"
    return "Moderate"


def render_region_card(zone, tier, peak_mag, event_count):
    """Renders a card for a seismic region based on its threat level."""
    palette = {
        "High": ("#EF4444", "rgba(239, 68, 68, 0.14)", "🔴 HIGH THREAT"),
        "Elevated": ("#F59E0B", "rgba(245, 158, 11, 0.14)", "🟠 ELEVATED THREAT"),
        "Moderate": ("#38BDF8", "rgba(56, 189, 248, 0.14)", "🔵 MODERATE THREAT"),
    }
    border_color, bg_color, badge_text = palette.get(tier, palette["Moderate"])

    st.markdown(
        f"""
        <div style="
            border-left: 5px solid {border_color};
            background-color: {bg_color};
            padding: 12px 16px;
            border-radius: 8px;
            margin: 8px 0 12px 0;
        ">
            <div style="font-weight: 700; color: {border_color}; margin-bottom: 4px;">
                {badge_text} — {zone}
            </div>
            <div style="font-size: 0.95rem;">
                Peak magnitude: <b>{peak_mag:.1f}</b> &nbsp;|&nbsp; Recorded events in view: <b>{event_count}</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_seismic_map(df):
    lat_col = "latitude" if "latitude" in df.columns else ("lat" if "lat" in df.columns else None)
    lon_col = "longitude" if "longitude" in df.columns else ("lon" if "lon" in df.columns else None)
    if not lat_col or not lon_col:
        return

    map_df = df[[lat_col, lon_col]].copy()
    map_df.columns = ["lat", "lon"]
    map_df["lat"] = map_df["lat"].astype(float)
    map_df["lon"] = map_df["lon"].astype(float)
    map_df = map_df.dropna(subset=["lat", "lon"])

    if not map_df.empty:
        st.subheader("Event Map")
        st.map(map_df)


def render_profile_sidebar(conn, username, role):
    """Render the sidebar with user profile info and logout button"""
    first_name, surname, _ = get_user_profile(conn, username)
    is_admin = role.strip().lower() == "admin"

    initials = get_initials(first_name, surname, username)
    full_name = f"{first_name} {surname}".strip() or username

    st.sidebar.markdown("---")
    uploaded_pic = st.sidebar.file_uploader(
        "Profile picture (optional)",
        type=["png", "jpg", "jpeg"],
        key="profile_pic_uploader",
    )

    if uploaded_pic is not None:
        st.sidebar.image(uploaded_pic, width=72, caption=full_name)
    else:
        # badge using first letter of first name and first letter of surname
        st.sidebar.markdown(
            f"""
            <div style="
                width: 64px;
                height: 64px;
                border-radius: 50%;
                background-color: #1E293B;
                border: 2px solid #38BDF8;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 22px;
                font-weight: bold;
                color: #F8FAFC;
                margin-bottom: 8px;
            ">{initials}</div>
            """,
            unsafe_allow_html=True,
        )

    st.sidebar.write(f"**{full_name}**")
    if is_admin:
        st.sidebar.success("Account role: Admin")
    else:
        st.sidebar.info("Account role: Normal User")

    if st.sidebar.button("Log out"):
        log_out()
        st.rerun()


def show_records_view(conn):
    st.subheader("Seismic Threat Records")

    zone_query = st.text_input("Search target zone")
    if zone_query.strip():
        df = search_records(conn, "target_zone", zone_query.strip())
    else:
        df = get_all_records(conn)

    if df.empty:
        st.info("No seismic records found.")
        return

    if "threat_mag" in df.columns:
        df = df.copy()
        df["threat_level"] = df["threat_mag"].apply(get_threat_level)

        high_count = int((df["threat_mag"] >= 5.5).sum())
        elevated_count = int(((df["threat_mag"] >= 4.0) & (df["threat_mag"] < 5.5)).sum())
        top_mag = df["threat_mag"].max()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Events", len(df))
        c2.metric("High (5.5+)", high_count)
        c3.metric("Elevated (4.0-5.4)", elevated_count)
        c4.metric("Max Magnitude", f"{top_mag:.1f}")

        if high_count > 0:
            st.error(f"High threat alert: {high_count} event(s) at magnitude 5.5 or higher.")
        elif elevated_count > 0:
            st.warning(f"Elevated threat: {elevated_count} event(s) between magnitude 4.0 and 5.4.")
        else:
            st.info("Moderate threat only: all events are below magnitude 4.0.")

        selected_tiers = st.multiselect(
            "Filter by threat level",
            ["Moderate", "Elevated", "High"],
            default=["Moderate", "Elevated", "High"],
        )
        df = df[df["threat_level"].isin(selected_tiers)]

    if "target_zone" in df.columns and "threat_mag" in df.columns and not df.empty:
        zones = sorted(df["target_zone"].dropna().unique())
        picked_zone = st.selectbox(
            "Pick a region from the database to check threat status",
            zones,
            key="region_threat_pick",
        )
        zone_df = df[df["target_zone"] == picked_zone]
        zone_max = float(zone_df["threat_mag"].max())
        zone_tier = get_threat_level(zone_max)
        render_region_card(picked_zone, zone_tier, zone_max, len(zone_df))

    render_seismic_map(df)
    st.dataframe(df, width="stretch")
    st.download_button(
        label="Download records as CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="seismic_records.csv",
        mime="text/csv",
    )


def show_admin_security_panel(conn, role):
    """Show the admin security panel if the user is an admin"""
    if role.strip().lower() != "admin":
        return

    st.markdown("---")
    st.subheader("Admin Security Monitor")

    locked_rows = get_locked_users(conn)
    st.caption("Locked accounts and unlock times:")
    if locked_rows:
        st.dataframe(
            [
                {
                    "username": r[0],
                    "first_name": r[1],
                    "surname": r[2],
                    "failed_attempts": r[3],
                    "unlock_time": r[4],
                }
                for r in locked_rows
            ],
            width="stretch",
            hide_index=True,
        )
        unlock_target = st.selectbox(
            "Unlock account early",
            [r[0] for r in locked_rows],
            key="admin_unlock_select",
        )
        if st.button("Unlock user", key="admin_unlock_btn"):
            unlock_user_account(conn, unlock_target)
            st.success(f"Unlocked {unlock_target}.")
            st.rerun()
    else:
        st.info("No users are currently locked.")

    st.caption("Recent login history:")
    history_rows = get_login_history(conn, limit=50)
    if history_rows:
        st.dataframe(
            [
                {
                    "id": r[0],
                    "username": r[1],
                    "role_attempted": r[2],
                    "status": r[3],
                    "details": r[4],
                    "logged_at": r[5],
                }
                for r in history_rows
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No login history recorded yet.")


def show_feedback_section(conn, username, role):
    st.markdown("---")
    st.subheader("Feedback")

    with st.form("feedback_form"):
        feedback_text = st.text_area("Share feedback about the dashboard or data")
        send_fb = st.form_submit_button("Send feedback")

    if send_fb:
        if not feedback_text.strip():
            st.error("Please type a feedback message first.")
        else:
            add_feedback(conn, username, role, feedback_text)
            st.success("Feedback sent.")
            st.rerun()

    # normal users see their own past feedback; admins see all feedback
    if role.strip().lower() == "admin":
        st.caption("Admin view: showing all submitted feedback.")
        rows = get_all_feedback(conn)
        if rows:
            st.dataframe(
                [
                    {
                        "id": r[0],
                        "username": r[1],
                        "role": r[2],
                        "message": r[3],
                        "created_at": r[4],
                    }
                    for r in rows
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("No feedback submitted yet.")
    else:
        my_rows = get_user_feedback(conn, username)
        if my_rows:
            st.caption("Your submitted feedback:")
            for _, msg, created_at in my_rows:
                st.write(f"- ({created_at}) {msg}")


conn = connect_database()
create_user_table(conn)
ensure_auth_tables_and_columns(conn)
create_feedback_table(conn)

try:
    st.title("Seismic Data App")

    if st.session_state["logged_in"]:
        require_login()
        current_user = st.session_state["username"]
        current_role = st.session_state.get("role", "user")
        render_profile_sidebar(conn, current_user, current_role)

        if current_role.strip().lower() == "admin":
            st.success(f"Welcome, {current_user}! (Admin access active)")
        else:
            st.success(f"Hello, {current_user}!")

        st.write("Use the menu on the left: **Data**, **Dashboard** and **Manage**.")

        show_records_view(conn)
        show_admin_security_panel(conn, current_role)
        show_feedback_section(conn, current_user, current_role)
    else:
        login_tab, register_tab, reset_tab = st.tabs(
            ["Log in", "Register", "Forgot password"]
        )

        with login_tab:
            login_mode = st.radio(
                "Sign in as",
                ["User", "Admin"],
                horizontal=True,
                key="login_mode_radio",
            )
            admin_passcode = ""
            if login_mode == "Admin":
                admin_passcode = st.text_input(
                    "Admin passkey",
                    type="password",
                    key="admin_passkey_input",
                )

            username = st.text_input("Username", key="login_username_input")
            render_live_otp_preview(conn, username)

            with st.form("login_form"):
                password = st.text_input("Password", type="password")
                otp_code = st.text_input("OTP code (if enabled)")
                submitted = st.form_submit_button("Log in")

            if submitted:
                role_attempt = "admin" if login_mode == "Admin" else "user"
                if login_mode == "Admin" and admin_passcode.strip() != ADMIN_CODE:
                    st.error("Invalid admin passkey.")
                else:
                    ok, message, logged_user = login_user(
                        conn,
                        username,
                        password,
                        otp_code=otp_code.strip() or None,
                        role_attempted=role_attempt,
                    )
                    if ok:
                        active_role = "admin" if login_mode == "Admin" else "user"
                        log_in(logged_user, active_role)
                        st.rerun()
                    else:
                        st.error(message)

        with register_tab:
            first_name = st.text_input("First name", key="reg_first_name")
            surname = st.text_input("Surname", key="reg_surname")
            username = st.text_input(
                "Username (leave blank to auto-assign user1, user2...)",
                key="reg_username",
            )
            password = st.text_input(
                "Choose a password (8+ chars, upper, lower, number, symbol)",
                type="password",
                key="reg_password",
            )

            level, feedback_msg = get_password_feedback(password)
            if level == "weak":
                st.error(feedback_msg)
            elif level == "medium":
                st.warning(feedback_msg)
            elif level == "strong":
                st.success(feedback_msg)
            else:
                st.caption(feedback_msg)

            confirm_password = st.text_input(
                "Confirm password", type="password", key="reg_confirm_password"
            )
            question = st.selectbox(
                "Security question", SECURITY_QUESTIONS, key="reg_question"
            )
            custom_question = st.text_input(
                "Custom security question (optional)", key="reg_custom_question"
            )
            answer = st.text_input("Security answer", key="reg_answer")
            use_otp = st.checkbox("Enable OTP", key="reg_use_otp")

            if st.button("Register", key="reg_submit"):
                ok, message = register_user(
                    conn,
                    first_name=first_name,
                    surname=surname,
                    username=username,
                    password=password,
                    confirm_password=confirm_password,
                    security_question=question,
                    security_answer=answer,
                    custom_question=custom_question,
                    use_otp=use_otp,
                )
                if ok:
                    st.success(message)
                else:
                    st.error(message)

        with reset_tab:
            with st.form("reset_form"):
                reset_user = st.text_input("Username")
                reset_answer = st.text_input("Security answer")
                new_pw = st.text_input("New password", type="password")
                confirm_pw = st.text_input("Confirm new password", type="password")
                reset_submitted = st.form_submit_button("Reset password")

            if reset_submitted:
                ok, message = reset_password_with_security(
                    conn,
                    reset_user,
                    reset_answer,
                    new_pw,
                    confirm_pw,
                )
                if ok:
                    st.success(message)
                else:
                    st.error(message)
finally:
    conn.close()