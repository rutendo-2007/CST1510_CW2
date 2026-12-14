"""
pages/3_Manage.py - Week 11: add, edit and delete rows.
"""

from pathlib import Path
import pandas as pd
import streamlit as st

from app_model.db import connect_database
from app_model.records import (
    add_record,
    delete_record,
    get_all_records,
    get_columns,
    load_csv,
    update_record,
)
from app_model.session import require_login
from fetch_data import PARAMS, RAW_FILE, URL, get_data, make_table, save_data, tidy_data

st.set_page_config(page_title="Manage", layout="wide")
require_login()

st.title("Manage the data")
conn = connect_database()

if st.button("Refresh Seismic Data"):
    if not Path(RAW_FILE).exists():
        raw_json = get_data(URL, PARAMS)
        if raw_json is not None:
            cleaned_df = tidy_data(make_table(raw_json, "features"))
            save_data(cleaned_df, Path(RAW_FILE))

    if Path(RAW_FILE).exists():
        count = load_csv(conn, Path(RAW_FILE))
        st.success(f"Loaded {count} records into the database.")
        st.rerun()
    else:
        st.warning("Could not fetch or find DATA/raw.csv to load.")

df = get_all_records(conn)
if df.empty:
    st.info("The database is empty. Run `python load_data.py` locally or click **Refresh Seismic Data** above.")
    conn.close()
    st.stop()

columns = get_columns(conn)
is_number = {c: pd.api.types.is_numeric_dtype(df[c]) for c in columns}

add_tab, edit_tab, delete_tab = st.tabs(["Add a row", "Edit a value", "Delete a row"])

with add_tab:
    with st.form("add_form"):
        values = {}
        for column in columns:
            if is_number[column]:
                values[column] = st.number_input(column, value=0.0)
            else:
                values[column] = st.text_input(column)
        if st.form_submit_button("Add row"):
            add_record(conn, values)
            st.success("Row added.")
            st.rerun()

with edit_tab:
    row_id = st.number_input("row_id (shown on the Data page)", min_value=1, step=1, key="edit_id")
    column = st.selectbox("Column to change", columns, key="edit_col")
    if is_number[column]:
        new_value = st.number_input("New value", value=0.0, key="edit_number")
    else:
        new_value = st.text_input("New value", key="edit_text")
    if st.button("Save change"):
        if update_record(conn, int(row_id), column, new_value):
            st.success("Updated.")
            st.rerun()
        else:
            st.error("No row has that id.")

with delete_tab:
    delete_id = st.number_input("row_id of the row to delete", min_value=1, step=1, key="delete_id")
    sure = st.checkbox("Yes, delete it for good")
    if st.button("Delete row", disabled=not sure):
        if delete_record(conn, int(delete_id)):
            st.success("Deleted.")
            st.rerun()
        else:
            st.error("No row has that id.")

conn.close()