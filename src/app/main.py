from fastapi import FastAPI, Depends, HTTPException, Query
from sqlmodel import Session, select
from datetime import date, datetime
from typing import List, Optional, Dict, Any
import subprocess
import os

from src.app.models import WorkoutSet, CardioSession, DailyMetric
from src.app.database import engine, init_db, get_session, sync_csvs_to_db, write_db_to_csvs
from src.ai_client import HealthParser

app = FastAPI(title="selfhunt Health & Fitness Tracker API", version="1.0.0")

@app.on_event("startup")
def on_startup():
    """Initialise database tables and load offline logs on startup."""
    init_db()
    try:
        sync_csvs_to_db()
    except Exception as e:
        print(f"Startup CSV sync failed: {e}. Starting with empty cache.")

# --- Synchronization Endpoints ---

@app.post("/api/sync/import", tags=["Sync"])
def import_csv_to_database():
    """Load local CSV file logs into the database cache."""
    try:
        sync_csvs_to_db()
        return {"status": "success", "message": "CSV logs imported successfully into DB."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to import CSV logs: {e}")

@app.post("/api/sync/export", tags=["Sync"])
def export_database_to_csv():
    """Flush database logs back to the local CSV templates."""
    try:
        write_db_to_csvs()
        return {"status": "success", "message": "Database cache exported successfully to CSV logs."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export logs: {e}")

# --- Workouts Endpoints ---

@app.get("/api/workouts", response_model=List[WorkoutSet], tags=["Workouts"])
def get_workouts(session: Session = Depends(get_session)):
    """Retrieve all workouts, sorted by date and time (newest first)."""
    return session.exec(select(WorkoutSet).order_by(WorkoutSet.date.desc(), WorkoutSet.time.desc())).all()

@app.post("/api/workouts", response_model=WorkoutSet, tags=["Workouts"])
def create_workout_set(workout: WorkoutSet, session: Session = Depends(get_session)):
    """Log a new resistance training set. Automatically recalculates volume and estimates 1RM."""
    # Recalculate values
    workout.calculated_volume = workout.weight * workout.reps
    workout.estimated_1rm = workout.weight * (1 + workout.reps / 30.0) if workout.reps > 1 else workout.weight
    
    # Calculate RPE / RIR
    if workout.rir is not None and workout.rpe is None:
        workout.rpe = 10.0 - workout.rir
    elif workout.rpe is not None and workout.rir is None:
        workout.rir = 10.0 - workout.rpe

    session.add(workout)
    session.commit()
    session.refresh(workout)
    
    # Flush back to CSV immediately to preserve offline-first state
    write_db_to_csvs()
    return workout

# --- Cardio Endpoints ---

@app.get("/api/cardio", response_model=List[CardioSession], tags=["Cardio"])
def get_cardio(session: Session = Depends(get_session)):
    """Retrieve all cardio activities, sorted by date."""
    return session.exec(select(CardioSession).order_by(CardioSession.date.desc())).all()

@app.post("/api/cardio", response_model=CardioSession, tags=["Cardio"])
def create_cardio_session(cardio: CardioSession, session: Session = Depends(get_session)):
    """Log a new cardio session."""
    session.add(cardio)
    session.commit()
    session.refresh(cardio)
    write_db_to_csvs()
    return cardio

# --- Daily Metrics Endpoints ---

@app.get("/api/metrics", response_model=List[DailyMetric], tags=["Metrics"])
def get_metrics(session: Session = Depends(get_session)):
    """Retrieve all daily biometric metric entries."""
    return session.exec(select(DailyMetric).order_by(DailyMetric.date.desc())).all()

@app.post("/api/metrics", response_model=DailyMetric, tags=["Metrics"])
def create_daily_metric(metric: DailyMetric, session: Session = Depends(get_session)):
    """Log or update daily metrics (weight, steps, sleep) or body measurements."""
    # Check if entry already exists for this date, if so, merge updates
    existing = session.exec(select(DailyMetric).where(DailyMetric.date == metric.date)).first()
    if existing:
        for k, v in metric.dict(exclude_unset=True).items():
            if k != "id":
                setattr(existing, k, v)
        session.add(existing)
        session.commit()
        session.refresh(existing)
        write_db_to_csvs()
        return existing
        
    session.add(metric)
    session.commit()
    session.refresh(metric)
    write_db_to_csvs()
    return metric

# --- AI Natural Language Parsing Endpoint ---

@app.post("/api/parse", tags=["AI Processing"])
def parse_raw_text_log(
    payload: Dict[str, str], 
    commit: bool = Query(default=False, description="Directly save parsed entries into database/CSVs"),
    session: Session = Depends(get_session)
):
    """
    Pass raw natural language text (e.g. 'Did 3 sets of 10 bench press at 80kg at RIR 2')
    and extract structured workouts, cardio, and health metrics.
    """
    text = payload.get("text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text input provided.")
        
    try:
        parser = HealthParser()
        parsed_data = parser.parse_log_text(text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Client Initialisation/Parsing failed: {e}")

    if "error" in parsed_data:
        raise HTTPException(status_code=422, detail=f"LLM parsing error: {parsed_data['error']}")

    # If commit is flagged, write entries to database
    if commit:
        today_date = date.today()
        
        # 1. Commit Workouts
        workouts = parsed_data.get("workouts", [])
        for w in workouts:
            try:
                # Recalculate fields
                weight = float(w.get("weight", 0.0))
                reps = int(w.get("reps", 0))
                vol = weight * reps
                one_rm = weight * (1 + reps / 30.0) if reps > 1 else weight
                
                rir = float(w.get("rir")) if w.get("rir") is not None else None
                rpe = float(w.get("rpe")) if w.get("rpe") is not None else None
                if rir is not None and rpe is None:
                    rpe = 10.0 - rir
                elif rpe is not None and rir is None:
                    rir = 10.0 - rpe

                db_w = WorkoutSet(
                    date=today_date,
                    time=datetime.now().strftime("%H:%M"),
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
            except Exception as e:
                print(f"Skipped parsing workout entry due to format error: {e}")
                
        # 2. Commit Cardio
        cardio = parsed_data.get("cardio", [])
        for c in cardio:
            try:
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
            except Exception as e:
                print(f"Skipped parsing cardio entry: {e}")
                
        # 3. Commit Daily Metrics
        metrics = parsed_data.get("metrics")
        if metrics:
            try:
                # Resolve Sunday body measurements dictionary if exists
                measurements = metrics.get("measurements", {})
                db_m = DailyMetric(
                    date=today_date,
                    morning_weight_kg=float(metrics.get("morning_weight_kg")) if metrics.get("morning_weight_kg") is not None else None,
                    steps=int(metrics.get("steps")) if metrics.get("steps") is not None else None,
                    sleep_hours=float(metrics.get("sleep_hours")) if metrics.get("sleep_hours") is not None else None,
                    sleep_score=int(metrics.get("sleep_score")) if metrics.get("sleep_score") is not None else None,
                    resting_heart_rate=int(metrics.get("resting_heart_rate")) if metrics.get("resting_heart_rate") is not None else None,
                    
                    neck_cm=float(measurements.get("neck_cm")) if measurements.get("neck_cm") is not None else None,
                    chest_cm=float(measurements.get("chest_cm")) if measurements.get("chest_cm") is not None else None,
                    waist_cm=float(measurements.get("waist_cm")) if measurements.get("waist_cm") is not None else None,
                    hips_cm=float(measurements.get("hips_cm")) if measurements.get("hips_cm") is not None else None,
                    bicep_l_cm=float(measurements.get("bicep_l_cm")) if measurements.get("bicep_l_cm") is not None else None,
                    bicep_r_cm=float(measurements.get("bicep_r_cm")) if measurements.get("bicep_r_cm") is not None else None,
                    thigh_l_cm=float(measurements.get("thigh_l_cm")) if measurements.get("thigh_l_cm") is not None else None,
                    thigh_r_cm=float(measurements.get("thigh_r_cm")) if measurements.get("thigh_r_cm") is not None else None,
                    calf_l_cm=float(measurements.get("calf_l_cm")) if measurements.get("calf_l_cm") is not None else None,
                    calf_r_cm=float(measurements.get("calf_r_cm")) if measurements.get("calf_r_cm") is not None else None,
                    notes=metrics.get("notes")
                )
                
                # Use standard merge logic for metrics to prevent duplicate dates
                existing_m = session.exec(select(DailyMetric).where(DailyMetric.date == today_date)).first()
                if existing_m:
                    for k, v in db_m.dict(exclude_unset=True).items():
                        if k != "id":
                            setattr(existing_m, k, v)
                    session.add(existing_m)
                else:
                    session.add(db_m)
            except Exception as e:
                print(f"Skipped parsing health metric entry: {e}")
                
        session.commit()
        write_db_to_csvs()
        
    return parsed_data

# --- Exporters Trigger Endpoints ---

@app.post("/api/export/pdf", tags=["Exporters"])
def trigger_pdf_generation():
    """Trigger the PDF generation compilation script."""
    try:
        # Run local pdf_generator module
        res = subprocess.run([".venv/bin/python3", "src/pdf_generator.py"], capture_output=True, text=True)
        if res.returncode != 0:
            raise HTTPException(status_code=500, detail=f"PDF compiler failed: {res.stderr}")
        return {"status": "success", "message": "Printable PDF generated successfully.", "output": res.stdout.strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute PDF compiler: {e}")

@app.post("/api/export/excel", tags=["Exporters"])
def trigger_excel_generation():
    """Trigger the Excel migration compilation script."""
    try:
        res = subprocess.run([".venv/bin/python3", "src/to_excel.py"], capture_output=True, text=True)
        if res.returncode != 0:
            raise HTTPException(status_code=500, detail=f"Excel exporter failed: {res.stderr}")
        return {"status": "success", "message": "Excel spreadsheet generated successfully.", "output": res.stdout.strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute Excel exporter: {e}")
