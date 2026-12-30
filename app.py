import os
import time
from datetime import datetime, timedelta, timezone
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

from token_store import load_tokens, save_tokens

st.set_page_config(page_title="Health & Training Dashboard", layout="wide")

# Targets (adjust anytime in Streamlit Secrets or here)
TARGET_WEIGHT_KG = float(os.environ.get("TARGET_WEIGHT_KG", 64.0))
WEEKLY_RUN_TARGET_KM = float(os.environ.get("WEEKLY_RUN_TARGET_KM", 35.0))
WEEKLY_STRENGTH_TARGET_HRS = float(os.environ.get("WEEKLY_STRENGTH_TARGET_HRS", 4.0))
DAILY_STEPS_TARGET = int(os.environ.get("DAILY_STEPS_TARGET", 10000))
DAILY_HYDRATION_TARGET_L = float(os.environ.get("DAILY_HYDRATION_TARGET_L", 3.5))

STRAVA_CLIENT_ID = st.secrets.get("315627", os.environ.get("315627", ""))
STRAVA_CLIENT_SECRET = st.secrets.get("540daba6958a1310f1865a7cae215073b4425da7", os.environ.get("540daba6958a1310f1865a7cae215073b4425da7", ""))

def get_valid_access_token() -> str:
    tokens = load_tokens("strava")
    if time.time() < tokens.get("expires_at", 0) - 120:
        return tokens["access_token"]

    resp = requests.post(
        "https://www.strava.com/oauth/token",
        data={
            "client_id": STRAVA_CLIENT_ID,
            "client_secret": STRAVA_CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": tokens["refresh_token"],
        },
        timeout=15,
    )
    resp.raise_for_status()
    new_tokens = resp.json()
    save_tokens(new_tokens, "strava")
    return new_tokens["access_token"]

@st.cache_data(ttl=900)
def fetch_strava_data():
    headers = {"Authorization": f"Bearer {get_valid_access_token()}"}

    # Athlete profile (weight)
    athlete_resp = requests.get("https://www.strava.com/api/v3/athlete", headers=headers, timeout=15)
    athlete_resp.raise_for_status()
    weight_kg = athlete_resp.json().get("weight") or 0.0

    # Last 30 days of activities
    after_ts = int((datetime.now(timezone.utc) - timedelta(days=30)).timestamp())
    act_resp = requests.get(
        "https://www.strava.com/api/v3/athlete/activities",
        headers=headers,
        params={"after": after_ts, "per_page": 100},
        timeout=15,
    )
    act_resp.raise_for_status()

    rows = []
    for act in act_resp.json():
        dist_km = round(act.get("distance", 0) / 1000.0, 2)
        dur_min = round(act.get("moving_time", 0) / 60.0, 1)
        pace = round(dur_min / dist_km, 2) if dist_km > 0 else None
        rows.append({
            "Date": datetime.fromisoformat(act["start_date_local"].replace("Z", "+00:00")).replace(tzinfo=None),
            "Name": act["name"],
            "Sport": act.get("sport_type", act.get("type", "Other")),
            "Distance (km)": dist_km,
            "Duration (min)": dur_min,
            "Avg HR": act.get("average_heartrate"),
            "Pace (min/km)": pace,
        })
    return weight_kg, pd.DataFrame(rows)

# Sidebar manual overrides for metrics Garmin will automate in v2
st.sidebar.title("Daily Inputs (v1)")
st.sidebar.caption("Steps & hydration can be logged here until Garmin Connect is added in v2.")
manual_steps = st.sidebar.number_input("Today's Steps", min_value=0, value=0, step=500)
manual_water = st.sidebar.number_input("Today's Hydration (L)", min_value=0.0, value=0.0, step=0.25)

if st.sidebar.button("Refresh Strava Data"):
    st.cache_data.clear()
    st.rerun()

# Load live data
try:
    weight_kg, df = fetch_strava_data()
except Exception as e:
    st.error(f"Could not load Strava data: {e}")
    st.stop()

st.title("Health & Performance Dashboard")
st.caption("Live Strava API v3  •  Auto-refreshing token via Supabase  •  Garmin v2 ready")

# Weekly calculations
now = datetime.now()
week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
this_week = df[df["Date"] >= week_start] if not df.empty else df

run_week_km = this_week[this_week["Sport"].str.contains("Run", case=False)]["Distance (km)"].sum() if not this_week.empty else 0.0
strength_week_hrs = (this_week[this_week["Sport"].str.contains("Weight|Strength", case=False)]["Duration (min)"].sum() / 60.0) if not this_week.empty else 0.0

# Top KPI Row
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Current Weight", f"{weight_kg:.1f} kg", f"Target: {TARGET_WEIGHT_KG} kg")
c2.metric("Today's Steps", f"{manual_steps:,}", f"Goal: {DAILY_STEPS_TARGET:,}")
c3.metric("This Week's Run", f"{run_week_km:.1f} km", f"{run_week_km - WEEKLY_RUN_TARGET_KM:+.1f} km vs target")
c4.metric("Weight Training", f"{strength_week_hrs:.1f} hrs", f"Target: {WEEKLY_STRENGTH_TARGET_HRS:.1f} hrs")
c5.metric("Hydration", f"{manual_water:.2f} L", f"Goal: {DAILY_HYDRATION_TARGET_L} L")

st.divider()

# Weekly Target Gauges
g1, g2 = st.columns(2)
with g1:
    fig_run = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=run_week_km,
        delta={"reference": WEEKLY_RUN_TARGET_KM},
        title={"text": "Weekly Mileage vs Target (km)"},
        gauge={"axis": {"range": [0, max(WEEKLY_RUN_TARGET_KM * 1.3, run_week_km + 5)]}},
    ))
    st.plotly_chart(fig_run, use_container_width=True)

with g2:
    fig_str = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=strength_week_hrs,
        delta={"reference": WEEKLY_STRENGTH_TARGET_HRS},
        title={"text": "Weekly Weight Training vs Target (hrs)"},
        gauge={"axis": {"range": [0, max(WEEKLY_STRENGTH_TARGET_HRS * 1.5, strength_week_hrs + 1)]}},
    ))
    st.plotly_chart(fig_str, use_container_width=True)

# Activity Drilldown
if df.empty:
    st.info("No activities found in the last 30 days.")
else:
    st.subheader("Recent Activity Drilldown")
    sports = sorted(df["Sport"].unique())
    selected = st.multiselect("Filter Sport Type", options=sports, default=sports)
    filtered = df[df["Sport"].isin(selected)]

    left, right = st.columns([3, 2])
    with left:
        fig_bar = px.bar(
            filtered.sort_values("Date"),
            x="Date", y="Duration (min)", color="Sport",
            hover_data=["Name", "Distance (km)", "Avg HR", "Pace (min/km)"],
            title="Workout Duration by Session (min)",
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with right:
        runs_df = filtered[filtered["Avg HR"].notna() & filtered["Pace (min/km)"].notna()]
        if not runs_df.empty:
            fig_hr = px.scatter(
                runs_df, x="Pace (min/km)", y="Avg HR", size="Distance (km)",
                hover_name="Name", title="Aerobic Efficiency: Avg HR vs Pace",
            )
            st.plotly_chart(fig_hr, use_container_width=True)
        else:
            st.info("No runs with heart rate and pace in the selected filter.")

    st.dataframe(filtered.sort_values("Date", ascending=False), use_container_width=True, hide_index=True)
