#!/usr/bin/env python3
"""
app_ui.py - Main Streamlit User Interface for selfhunt.
Provides a premium dark-themed dashboard, AI natural language logging,
manual logging forms, RAG fitness chatbot, and raw data viewer.
"""
import os
import sys
import pandas as pd
import streamlit as st
import datetime
from typing import Dict, Any

# Ensure we can import from src
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analytics import load_dataframes, get_weekly_health_summary, get_strength_progression, get_cardio_stats, get_correlations
from src.pdf_generator import load_settings
from src.rag_system import FitnessChatbot
from src.app.models import WorkoutSet, CardioSession, DailyMetric
from src.app.database import engine, init_db, sync_csvs_to_db, write_db_to_csvs
from sqlmodel import Session, select

# Setup Page
st.set_page_config(
    page_title="selfhunt | Fitness Tracker",
    page_icon="🏹",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Dark Mode Glassmorphism Theme Injection
CUSTOM_CSS = """
<style>
    /* Dark Theme Core */
    .stApp {
        background-color: #0e1117;
        color: #e2e8f0;
        font-family: 'Segoe UI', Inter, sans-serif;
    }
    
    /* Title and Headers Styling */
    h1 {
        background: linear-gradient(135deg, #adcbe3 0%, #4b86b4 50%, #2a4d69 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 32px !important;
        font-weight: 800 !important;
        letter-spacing: -0.5px;
        margin-bottom: 20px !important;
    }
    h2, h3 {
        color: #adcbe3 !important;
        font-weight: 600 !important;
    }
    
    /* Card Glassmorphism */
    div[data-testid="stMetricValue"] {
        font-size: 24px !important;
        font-weight: 700 !important;
        color: #4b86b4 !important;
    }
    .metric-card {
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 15px;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.1);
        backdrop-filter: blur(5px);
        -webkit-backdrop-filter: blur(5px);
        text-align: center;
    }
    
    /* Tabs Customization */
    button[data-baseweb="tab"] {
        font-size: 14px !important;
        font-weight: 600 !important;
        color: #e2e8f0 !important;
        border-bottom: 2px solid transparent !important;
    }
    button[aria-selected="true"] {
        color: #4b86b4 !important;
        border-bottom: 2px solid #4b86b4 !important;
    }
    
    /* Input Styling */
    div[data-baseweb="input"] {
        background-color: #1a202c !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        border-radius: 8px !important;
        color: #e2e8f0 !important;
    }
    
    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background-color: #121620 !important;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    /* Log Message Banner */
    .success-banner {
        padding: 10px;
        background-color: rgba(72, 187, 120, 0.15);
        border: 1px solid rgb(72, 187, 120);
        border-radius: 6px;
        color: #9ae6b4;
        margin-bottom: 12px;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# Initialization
init_db()
settings = load_settings()
units = settings.get("units", {"weight": "kg", "distance": "km", "measurements": "cm"})
intensity_mode = settings.get("intensity", {}).get("metric", "RIR")

# Sidebar Details
st.sidebar.markdown("# 🏹 selfhunt Portal")
st.sidebar.markdown(f"**Tracking Units:** {units['weight']} | {units['distance']} | {units['measurements']}")
st.sidebar.markdown(f"**Intensity Preference:** {intensity_mode}")

st.sidebar.markdown("---")
st.sidebar.markdown("### ⚙️ Quick Actions")

# Trigger Builds
if st.sidebar.button("📊 Sync CSVs to DB"):
    try:
        sync_csvs_to_db()
        st.sidebar.success("Database cache updated!")
    except Exception as e:
        st.sidebar.error(f"Sync error: {e}")

if st.sidebar.button("📄 Generate Printable PDF"):
    with st.spinner("Compiling PDF summary..."):
        try:
            import subprocess
            res = subprocess.run([sys.executable, "src/pdf_generator.py"], capture_output=True, text=True)
            if res.returncode == 0:
                st.sidebar.success("PDF summary generated!")
            else:
                st.sidebar.error(f"Failed: {res.stderr}")
        except Exception as e:
            st.sidebar.error(str(e))

if st.sidebar.button("Excel Export (.xlsx)"):
    with st.spinner("Migrating logs..."):
        try:
            import subprocess
            res = subprocess.run([sys.executable, "src/to_excel.py"], capture_output=True, text=True)
            if res.returncode == 0:
                st.sidebar.success("Excel sheet exported!")
            else:
                st.sidebar.error(f"Failed: {res.stderr}")
        except Exception as e:
            st.sidebar.error(str(e))

# Download Buttons
if os.path.exists("selfhunt_worklog.pdf"):
    with open("selfhunt_worklog.pdf", "rb") as f:
        st.sidebar.download_button(
            label="Download Printable PDF",
            data=f,
            file_name="selfhunt_worklog.pdf",
            mime="application/pdf"
        )
        
if os.path.exists("selfhunt_worklog.xlsx"):
    with open("selfhunt_worklog.xlsx", "rb") as f:
        st.sidebar.download_button(
            label="Download Excel Workbook",
            data=f,
            file_name="selfhunt_worklog.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# Garmin Sync Action
st.sidebar.markdown("---")
st.sidebar.markdown("### ⌚ Garmin Connect")
if st.sidebar.button("Sync Garmin Connect"):
    with st.spinner("Fetching Garmin daily wellness logs..."):
        try:
            import subprocess
            res = subprocess.run([sys.executable, "src/sync_garmin.py"], capture_output=True, text=True)
            st.sidebar.text(res.stdout)
            st.sidebar.success("Garmin sync task finished!")
        except Exception as e:
            st.sidebar.error(f"Sync execution failed: {e}")

# Header title
st.title("selfhunt Health & Workout Logger")

# Load dataframes
w_df, c_df, m_df = load_dataframes()

# Layout Dashboard tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Dashboard",
    "🤖 AI Logging", 
    "✍️ Manual Logger",
    "💬 Fitness Coach (RAG)",
    "🗃️ Raw Logs Viewer"
])

# TAB 1: DASHBOARD
with tab1:
    st.subheader("Milestones & Aggregates")
    
    # 1. Summary Cards
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        latest_weight = "N/A"
        if not m_df.empty and 'morning_weight_kg' in m_df.columns:
            m_valid = m_df[m_df['morning_weight_kg'].notna()]
            if not m_valid.empty:
                latest_weight = f"{m_valid.iloc[-1]['morning_weight_kg']} {units['weight']}"
        st.markdown(f'<div class="metric-card"><div style="font-size: 11px; text-transform: uppercase; color: #888;">Morning Weight</div><div style="font-size: 22px; font-weight: bold; color: #4b86b4;">{latest_weight}</div></div>', unsafe_allow_html=True)
        
    with col2:
        avg_steps = 0
        if not m_df.empty and 'steps' in m_df.columns:
            avg_steps = int(m_df['steps'].mean())
        st.markdown(f'<div class="metric-card"><div style="font-size: 11px; text-transform: uppercase; color: #888;">Avg Daily Steps</div><div style="font-size: 22px; font-weight: bold; color: #4b86b4;">{avg_steps:,}</div></div>', unsafe_allow_html=True)
        
    with col3:
        avg_sleep = 0.0
        if not m_df.empty and 'sleep_hours' in m_df.columns:
            avg_sleep = round(m_df['sleep_hours'].mean(), 1)
        st.markdown(f'<div class="metric-card"><div style="font-size: 11px; text-transform: uppercase; color: #888;">Avg Sleep Duration</div><div style="font-size: 22px; font-weight: bold; color: #4b86b4;">{avg_sleep} hours</div></div>', unsafe_allow_html=True)
        
    with col4:
        total_workouts = 0
        if not w_df.empty:
            total_workouts = len(w_df['date'].unique())
        st.markdown(f'<div class="metric-card"><div style="font-size: 11px; text-transform: uppercase; color: #888;">Total Workouts</div><div style="font-size: 22px; font-weight: bold; color: #4b86b4;">{total_workouts} days</div></div>', unsafe_allow_html=True)

    st.markdown("---")
    # 2. Charts grid
    def draw_line_chart(df, x_col, y_col, label, color="#4b86b4"):
        from matplotlib.figure import Figure
        import matplotlib.dates as mdates
        
        fig = Figure(figsize=(6, 3), dpi=150)
        fig.patch.set_facecolor('#0e1117')
        ax = fig.subplots()
        ax.set_facecolor('#0e1117')
        
        df_sorted = df.sort_values(x_col)
        ax.plot(df_sorted[x_col], df_sorted[y_col], color=color, marker='o', markersize=3, linewidth=1.5)
        ax.tick_params(colors='#e2e8f0', labelsize=8)
        ax.grid(True, color=(1.0, 1.0, 1.0, 0.05), linestyle=':', linewidth=0.5)
        
        for spine in ax.spines.values():
            spine.set_color((1.0, 1.0, 1.0, 0.1))
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        
        if pd.api.types.is_datetime64_any_dtype(df_sorted[x_col]):
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
            fig.autofmt_xdate()
            
        fig.tight_layout()
        return fig

    def draw_bar_chart(df, x_col, y_col, label, color="#4b86b4"):
        from matplotlib.figure import Figure
        import matplotlib.dates as mdates
        
        fig = Figure(figsize=(6, 3), dpi=150)
        fig.patch.set_facecolor('#0e1117')
        ax = fig.subplots()
        ax.set_facecolor('#0e1117')
        
        df_sorted = df.sort_values(x_col)
        ax.bar(df_sorted[x_col], df_sorted[y_col], color=color, alpha=0.85, width=0.6)
        ax.tick_params(colors='#e2e8f0', labelsize=8)
        ax.grid(True, color=(1.0, 1.0, 1.0, 0.05), linestyle=':', linewidth=0.5)
        
        for spine in ax.spines.values():
            spine.set_color((1.0, 1.0, 1.0, 0.1))
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        
        if pd.api.types.is_datetime64_any_dtype(df_sorted[x_col]):
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
            fig.autofmt_xdate()
            
        fig.tight_layout()
        return fig

    st.subheader("Daily Biometrics timelines")
    c_left, c_right = st.columns(2)
    with c_left:
        # Weight Chart
        if not m_df.empty and 'morning_weight_kg' in m_df.columns and m_df['morning_weight_kg'].notna().any():
            df_w = m_df[m_df['morning_weight_kg'].notna()].sort_values('date')
            st.markdown("**Body Weight Trend**")
            fig_weight = draw_line_chart(df_w, 'date', 'morning_weight_kg', 'Weight', color='#4b86b4')
            st.pyplot(fig_weight, clear_figure=True)
        else:
            st.info("No weight logs available to plot weight trend.")
            
    with c_right:
        # Steps Chart
        if not m_df.empty and 'steps' in m_df.columns and m_df['steps'].notna().any():
            df_s = m_df[m_df['steps'].notna()].sort_values('date')
            st.markdown("**Daily Step History**")
            fig_steps = draw_bar_chart(df_s, 'date', 'steps', 'Steps', color='#adcbe3')
            st.pyplot(fig_steps, clear_figure=True)
        else:
            st.info("No step logs available to plot daily steps.")

    st.markdown("---")
    
    # 3. Strength Progression Sub-Section
    st.subheader("Strength & Volume Progression Curves")
    if not w_df.empty:
        ex_names = w_df['exercise_name'].unique()
        selected_ex = st.selectbox("Select Lift to Analyze", options=sorted(ex_names))
        
        if selected_ex:
            prog_df = get_strength_progression(w_df, selected_ex)
            if not prog_df.empty:
                col_chart_left, col_chart_right = st.columns(2)
                with col_chart_left:
                    st.markdown(f"**Estimated 1RM Trend (Max Strength) - {selected_ex}**")
                    fig_1rm = draw_line_chart(prog_df, 'date', 'max_1rm', '1RM', color='#4b86b4')
                    st.pyplot(fig_1rm, clear_figure=True)
                with col_chart_right:
                    st.markdown(f"**Daily Training Volume (kg) - {selected_ex}**")
                    fig_vol = draw_bar_chart(prog_df, 'date', 'total_volume', 'Volume', color='#adcbe3')
                    st.pyplot(fig_vol, clear_figure=True)
                    
                # Lift metrics
                st.markdown(f"**Peak Performance Summary - {selected_ex}:**")
                stat_col1, stat_col2, stat_col3 = st.columns(3)
                stat_col1.metric("Max Weight Lifted", f"{prog_df['max_weight'].max()} {units['weight']}")
                stat_col2.metric("Max Estimated 1RM", f"{round(prog_df['max_1rm'].max(), 1)} {units['weight']}")
                stat_col3.metric("Total Sets Recorded", f"{int(prog_df['sets_performed'].sum())} sets")
    else:
        st.info("No resistance training workout logs available to analyze lift metrics.")

# TAB 2: AI LOGGING
with tab2:
    st.subheader("Low-Friction AI Logging Panel")
    st.markdown("Speak or type naturally. The model will parse your logs, extract sets, cardio, and morning metrics, and structure them.")
    
    user_input = st.text_area(
        label="Type workout log or paste dictation transcription:",
        placeholder="E.g., Squatted 120kg for 3 sets of 5 reps at RPE 9. Morning weight was 78.5kg and walked 12,000 steps today.",
        height=150
    )
    
    col_ai_btn, col_commit_check = st.columns([1, 4])
    parse_btn = col_ai_btn.button("Analyze Input")
    
    if parse_btn and user_input.strip():
        with st.spinner("LLM Parsing natural language..."):
            try:
                chatbot = FitnessChatbot()
                parsed_res = chatbot.parser.parse_log_text(user_input)
                
                st.session_state["parsed_log_cache"] = parsed_res
                st.success("Successfully analyzed!")
            except Exception as e:
                st.error(f"Failed to connect to LLM: {e}. Check key in .env or model setup in settings.json.")

    # Show Parsed Review and Log trigger
    if "parsed_log_cache" in st.session_state:
        cache = st.session_state["parsed_log_cache"]
        st.markdown("### 🔍 Extracted Information Preview")
        
        # Workouts
        workouts = cache.get("workouts", [])
        if workouts:
            st.markdown("**Resistance Exercises:**")
            st.table(workouts)
            
        # Cardio
        cardio = cache.get("cardio", [])
        if cardio:
            st.markdown("**Cardio Sessions:**")
            st.table(cardio)
            
        # Metrics
        metrics = cache.get("metrics", {})
        if metrics:
            st.markdown("**Biometrics & Sunday measurements:**")
            st.json(metrics)
            
        # Log to Database button
        if st.button("💾 Confirm & Log to CSVs / Database Cache", type="primary"):
            with st.spinner("Saving data..."):
                try:
                    # We can use API parse commit trigger or direct database logic
                    # To keep it local-first, write to database using session and write to CSV
                    with Session(engine) as session:
                        today_date = datetime.date.today()
                        
                        # Save workouts
                        for w in workouts:
                            weight = float(w.get("weight", 0.0))
                            reps = int(w.get("reps", 0))
                            vol = weight * reps
                            one_rm = weight * (1 + reps/30.0) if reps > 1 else weight
                            rir = float(w.get("rir")) if w.get("rir") is not None else None
                            rpe = float(w.get("rpe")) if w.get("rpe") is not None else None
                            
                            # Deduce RIR/RPE
                            if rir is not None and rpe is None:
                                rpe = 10.0 - rir
                            elif rpe is not None and rir is None:
                                rir = 10.0 - rpe
                                
                            db_w = WorkoutSet(
                                date=today_date,
                                time=datetime.datetime.now().strftime("%H:%M"),
                                exercise_name=w.get("exercise_name"),
                                equipment_type=w.get("equipment_type", "barbell"),
                                weight=weight,
                                barbell_weight_included=w.get("barbell_weight_included", True),
                                set_number=w.get("set_number", 1),
                                reps=reps,
                                rir=rir,
                                rpe=rpe,
                                calculated_volume=vol,
                                estimated_1rm=round(one_rm, 2),
                                notes=w.get("notes")
                            )
                            session.add(db_w)
                            
                        # Save cardio
                        for c in cardio:
                            db_c = CardioSession(
                                date=today_date,
                                activity_type=c.get("activity_type"),
                                duration_minutes=float(c.get("duration_minutes", 0.0)),
                                distance_km=float(c.get("distance_km")) if c.get("distance_km") is not None else None,
                                avg_heart_rate=int(c.get("avg_heart_rate")) if c.get("avg_heart_rate") is not None else None,
                                calories_burned=float(c.get("calories_burned")) if c.get("calories_burned") is not None else None,
                                notes=c.get("notes")
                            )
                            session.add(db_c)
                            
                        # Save Daily metrics
                        if metrics:
                            # Sunday measurements
                            db_m = DailyMetric(
                                date=today_date,
                                morning_weight_kg=float(metrics.get("morning_weight_kg")) if metrics.get("morning_weight_kg") is not None else None,
                                steps=int(metrics.get("steps")) if metrics.get("steps") is not None else None,
                                sleep_hours=float(metrics.get("sleep_hours")) if metrics.get("sleep_hours") is not None else None,
                                sleep_score=int(metrics.get("sleep_score")) if metrics.get("sleep_score") is not None else None,
                                resting_heart_rate=int(metrics.get("resting_heart_rate")) if metrics.get("resting_heart_rate") is not None else None,
                                
                                neck_cm=float(metrics.get("neck_cm")) if metrics.get("neck_cm") is not None else None,
                                chest_cm=float(metrics.get("chest_cm")) if metrics.get("chest_cm") is not None else None,
                                waist_cm=float(metrics.get("waist_cm")) if metrics.get("waist_cm") is not None else None,
                                hips_cm=float(metrics.get("hips_cm")) if metrics.get("hips_cm") is not None else None,
                                bicep_l_cm=float(metrics.get("bicep_l_cm")) if metrics.get("bicep_l_cm") is not None else None,
                                bicep_r_cm=float(metrics.get("bicep_r_cm")) if metrics.get("bicep_r_cm") is not None else None,
                                thigh_l_cm=float(metrics.get("thigh_l_cm")) if metrics.get("thigh_l_cm") is not None else None,
                                thigh_r_cm=float(metrics.get("thigh_r_cm")) if metrics.get("thigh_r_cm") is not None else None,
                                calf_l_cm=float(metrics.get("calf_l_cm")) if metrics.get("calf_l_cm") is not None else None,
                                calf_r_cm=float(metrics.get("calf_r_cm")) if metrics.get("calf_r_cm") is not None else None,
                                notes=metrics.get("notes")
                            )
                            
                            existing_m = session.exec(select(DailyMetric).where(DailyMetric.date == today_date)).first()
                            if existing_m:
                                for k, v in db_m.dict(exclude_unset=True).items():
                                    if k != "id":
                                        setattr(existing_m, k, v)
                                session.add(existing_m)
                            else:
                                session.add(db_m)
                                
                        session.commit()
                        write_db_to_csvs()
                        
                    st.success("Log added and CSV templates updated successfully!")
                    del st.session_state["parsed_log_cache"]
                    # Reread values
                    st.rerun()
                except Exception as e:
                    st.error(f"Error logging information: {e}")

# TAB 3: MANUAL LOGGER
with tab3:
    st.subheader("Manual Form Logging")
    manual_sub_tab1, manual_sub_tab2, manual_sub_tab3 = st.tabs([
        "💪 Workout Set",
        "🏃 Cardio Session",
        "⚖️ Biometrics & Sunday Measurements"
    ])
    
    with manual_sub_tab1:
        st.markdown("**Add Gym Workout Entry**")
        with st.form("manual_workout_form"):
            w_date = st.date_input("Date", value=datetime.date.today())
            w_time = st.text_input("Time (HH:MM)", value=datetime.datetime.now().strftime("%H:%M"))
            w_exercise = st.text_input("Exercise Name (e.g. Squat)")
            w_equipment = st.selectbox("Equipment", options=["barbell", "dumbbell", "kettlebell", "bodyweight", "cable", "machine"])
            w_weight = st.number_input(f"Weight ({units['weight']})", min_value=0.0, step=0.5)
            w_bar = st.checkbox("Is bar weight included in total?", value=True)
            w_set = st.number_input("Set Number", min_value=1, value=1, step=1)
            w_reps = st.number_input("Reps", min_value=1, value=5, step=1)
            
            w_intensity = 0.0
            if intensity_mode == "RIR":
                w_intensity = st.number_input("Reps in Reserve (RIR)", min_value=0.0, max_value=10.0, value=2.0, step=0.5)
            else:
                w_intensity = st.number_input("Rate of Perceived Exertion (RPE)", min_value=1.0, max_value=10.0, value=8.0, step=0.5)
                
            w_notes = st.text_input("Notes")
            submit_w = st.form_submit_button("Save Workout Set")
            
            if submit_w and w_exercise:
                with Session(engine) as session:
                    vol = w_weight * w_reps
                    one_rm = w_weight * (1 + w_reps / 30.0) if w_reps > 1 else w_weight
                    
                    rir = w_intensity if intensity_mode == "RIR" else 10.0 - w_intensity
                    rpe = 10.0 - w_intensity if intensity_mode == "RIR" else w_intensity
                    
                    db_w = WorkoutSet(
                        date=w_date,
                        time=w_time,
                        exercise_name=w_exercise,
                        equipment_type=w_equipment,
                        weight=w_weight,
                        barbell_weight_included=w_bar,
                        set_number=w_set,
                        reps=w_reps,
                        rir=rir,
                        rpe=rpe,
                        calculated_volume=vol,
                        estimated_1rm=round(one_rm, 2),
                        notes=w_notes
                    )
                    session.add(db_w)
                    session.commit()
                    write_db_to_csvs()
                st.success("Set saved successfully!")
                st.rerun()

    with manual_sub_tab2:
        st.markdown("**Add Cardio Session**")
        with st.form("manual_cardio_form"):
            c_date = st.date_input("Date", value=datetime.date.today())
            c_type = st.text_input("Activity (Running, Cycling, Swimming, Walking)")
            c_dur = st.number_input("Duration (minutes)", min_value=0.0, step=1.0)
            c_dist = st.number_input(f"Distance ({units['distance']})", min_value=0.0, step=0.1)
            c_hr = st.number_input("Average Heart Rate (bpm)", min_value=0, step=1)
            c_cal = st.number_input("Calories Burned", min_value=0.0, step=10.0)
            c_notes = st.text_input("Notes")
            submit_c = st.form_submit_button("Save Cardio Session")
            
            if submit_c and c_type:
                with Session(engine) as session:
                    db_c = CardioSession(
                        date=c_date,
                        activity_type=c_type,
                        duration_minutes=c_dur,
                        distance_km=c_dist if c_dist > 0.0 else None,
                        avg_heart_rate=c_hr if c_hr > 0 else None,
                        calories_burned=c_cal if c_cal > 0.0 else None,
                        notes=c_notes
                    )
                    session.add(db_c)
                    session.commit()
                    write_db_to_csvs()
                st.success("Cardio session saved!")
                st.rerun()

    with manual_sub_tab3:
        st.markdown("**Log Biometrics & Measurements**")
        with st.form("manual_metrics_form"):
            m_date = st.date_input("Date", value=datetime.date.today())
            m_weight = st.number_input(f"Morning Weight ({units['weight']})", min_value=0.0, step=0.1)
            m_steps = st.number_input("Daily Steps", min_value=0, step=500)
            m_sleep = st.number_input("Sleep Duration (hours)", min_value=0.0, max_value=24.0, step=0.1)
            m_sleep_s = st.number_input("Sleep Score (1-100)", min_value=0, max_value=100, step=1)
            m_rhr = st.number_input("Resting Heart Rate (bpm)", min_value=0, step=1)
            
            # Sunday measurements check
            st.markdown(f"**Sunday Body Dimensions ({units['measurements']})**")
            col_dim1, col_dim2 = st.columns(2)
            with col_dim1:
                neck = st.number_input("Neck", min_value=0.0, step=0.1)
                chest = st.number_input("Chest", min_value=0.0, step=0.1)
                waist = st.number_input("Waist", min_value=0.0, step=0.1)
                hips = st.number_input("Hips", min_value=0.0, step=0.1)
            with col_dim2:
                bicep_l = st.number_input("Bicep (Left)", min_value=0.0, step=0.1)
                bicep_r = st.number_input("Bicep (Right)", min_value=0.0, step=0.1)
                thigh_l = st.number_input("Thigh (Left)", min_value=0.0, step=0.1)
                thigh_r = st.number_input("Thigh (Right)", min_value=0.0, step=0.1)
                
            m_notes = st.text_input("Notes")
            submit_m = st.form_submit_button("Save Metrics")
            
            if submit_m:
                with Session(engine) as session:
                    db_m = DailyMetric(
                        date=m_date,
                        morning_weight_kg=m_weight if m_weight > 0.0 else None,
                        steps=m_steps if m_steps > 0 else None,
                        sleep_hours=m_sleep if m_sleep > 0.0 else None,
                        sleep_score=m_sleep_s if m_sleep_s > 0 else None,
                        resting_heart_rate=m_rhr if m_rhr > 0 else None,
                        neck_cm=neck if neck > 0.0 else None,
                        chest_cm=chest if chest > 0.0 else None,
                        waist_cm=waist if waist > 0.0 else None,
                        hips_cm=hips if hips > 0.0 else None,
                        bicep_l_cm=bicep_l if bicep_l > 0.0 else None,
                        bicep_r_cm=bicep_r if bicep_r > 0.0 else None,
                        thigh_l_cm=thigh_l if thigh_l > 0.0 else None,
                        thigh_r_cm=thigh_r if thigh_r > 0.0 else None,
                        notes=m_notes
                    )
                    
                    existing_m = session.exec(select(DailyMetric).where(DailyMetric.date == m_date)).first()
                    if existing_m:
                        for k, v in db_m.dict(exclude_unset=True).items():
                            if k != "id":
                                setattr(existing_m, k, v)
                        session.add(existing_m)
                    else:
                        session.add(db_m)
                    session.commit()
                    write_db_to_csvs()
                st.success("Daily metrics saved!")
                st.rerun()

# TAB 4: CHATBOT (RAG)
with tab4:
    st.subheader("Chat with your Health Data")
    st.markdown("Ask natural questions about strength progressions, weight deltas, steps correlation, or cardiovascular health.")
    
    # Initialize chatbot
    if "chatbot" not in st.session_state:
        st.session_state["chatbot"] = FitnessChatbot()
        st.session_state["chat_history"] = []
        
    # Render chat history
    for msg in st.session_state["chat_history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            
    # Input field
    if user_query := st.chat_input("E.g., How much has my squat 1RM improved? Or: Summarize my steps last week."):
        # Render user message
        with st.chat_message("user"):
            st.markdown(user_query)
        st.session_state["chat_history"].append({"role": "user", "content": user_query})
        
        # Query chatbot
        with st.spinner("AI Coach analyzing logs..."):
            response = st.session_state["chatbot"].chat(user_query)
            
        # Render AI response
        with st.chat_message("assistant"):
            st.markdown(response)
        st.session_state["chat_history"].append({"role": "assistant", "content": response})

# TAB 5: RAW DATA VIEWER
with tab5:
    st.subheader("Raw Data Worklogs")
    log_select = st.selectbox("Select Sheet to View", options=["Resistance Training Workouts", "Cardio Sessions", "Daily Biometrics"])
    
    if log_select == "Resistance Training Workouts":
        if not w_df.empty:
            st.table(w_df.sort_values(by=['date', 'time'], ascending=False).head(50))
        else:
            st.info("Workouts sheet is empty.")
    elif log_select == "Cardio Sessions":
        if not c_df.empty:
            st.table(c_df.sort_values(by='date', ascending=False).head(50))
        else:
            st.info("Cardio sheet is empty.")
    else:
        if not m_df.empty:
            st.table(m_df.sort_values(by='date', ascending=False).head(50))
        else:
            st.info("Daily Metrics sheet is empty.")
