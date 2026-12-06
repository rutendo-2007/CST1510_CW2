"""
pages/2_Dashboard.py - Week 11: numbers and charts about the data.
Question: Which selected category has the highest average for the chosen number column?
"""

import streamlit as st

from app_model.db import connect_database
from app_model.records import get_all_records
from app_model.session import require_login

st.set_page_config(page_title="Dashboard", layout="wide")
require_login()

st.title("Dashboard")
conn = connect_database()
df = get_all_records(conn)
conn.close()

if df.empty:
    st.info("The database is empty. Run `python load_data.py` in the terminal first.")
    st.stop()

# add threat level labels if magnitude is available
if "threat_mag" in df.columns:
    def _tier(mag):
        if mag >= 5.5:
            return "High"
        if mag >= 4.0:
            return "Elevated"
        return "Moderate"

    df = df.copy()
    df["threat_tier"] = df["threat_mag"].apply(_tier)

# choose what to look at
text_columns = list(df.select_dtypes(exclude="number").columns)
number_columns = [c for c in df.select_dtypes("number").columns if c != "row_id"]

category = st.sidebar.selectbox("Group by (text column)", text_columns)
value = st.sidebar.selectbox("Measure (number column)", number_columns)

# filter
choices = sorted(df[category].dropna().unique())
chosen = st.sidebar.multiselect(f"Show these {category} values", choices, default=choices)
df = df[df[category].isin(chosen)].dropna(subset=[value])

if df.empty:
    st.warning("No rows match these filters.")
    st.stop()

# show quick severity alert when threat_mag exists
if "threat_mag" in df.columns:
    high_quakes = int((df["threat_mag"] >= 5.5).sum())
    elevated_quakes = int(((df["threat_mag"] >= 4.0) & (df["threat_mag"] < 5.5)).sum())
    if high_quakes > 0:
        st.error(f"High threat alert: {high_quakes} event(s) at magnitude 5.5 or above.")
    elif elevated_quakes > 0:
        st.warning(f"Elevated activity: {elevated_quakes} event(s) between magnitude 4.0 and 5.4.")
    else:
        st.info("Moderate events only in current selection.")

# headline numbers
c1, c2, c3 = st.columns(3)
c1.metric("Rows", len(df))
c2.metric(f"Average {value}", round(df[value].mean(), 2))
c3.metric(f"Highest {value}", df[value].max())

# answer which group has the highest average for the selected measure
group_means = df.groupby(category)[value].mean()
if not group_means.empty:
    top_group = group_means.idxmax()
    top_avg = group_means.max()
    st.caption(f"Highest average {value}: **{top_group}** ({top_avg:.2f})")

# charts
left, right = st.columns(2)
left.subheader(f"Rows per {category}")
left.bar_chart(df[category].value_counts())
right.subheader(f"Average {value} per {category}")
right.bar_chart(group_means)

st.subheader(f"Every row: {value}")
st.line_chart(df[value].reset_index(drop=True))