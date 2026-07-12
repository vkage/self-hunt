import os
import csv
from datetime import datetime
from sqlmodel import SQLModel, create_engine, Session, select
from dotenv import load_dotenv

# Import our models
from src.app.models import WorkoutSet, CardioSession, DailyMetric

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///selfhunt.db")
TEMPLATES_DIR = "templates"

# Connect to database. SQLite requires check_same_thread=False for FastAPI.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)

def init_db():
    """Create database tables if they do not exist."""
    SQLModel.metadata.create_all(engine)

def get_session():
    """Dependency generator for database sessions."""
    with Session(engine) as session:
        yield session

def sync_csvs_to_db():
    """Load offline CSV file entries and reload them into the database cache."""
    init_db()
    with Session(engine) as session:
        # Clear existing tables to ensure a clean sync with the CSV source of truth
        session.query(WorkoutSet).delete()
        session.query(CardioSession).delete()
        session.query(DailyMetric).delete()
        session.commit()
        
        # 1. Sync workouts
        workouts_csv = os.path.join(TEMPLATES_DIR, "workouts.csv")
        if os.path.exists(workouts_csv):
            with open(workouts_csv, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if not row.get("date"):
                        continue
                    db_row = WorkoutSet(
                        date=datetime.strptime(row["date"], "%Y-%m-%d").date(),
                        time=row.get("time", "08:00"),
                        exercise_name=row["exercise_name"],
                        equipment_type=row.get("equipment_type", "barbell"),
                        weight=float(row["weight"]) if row.get("weight") else 0.0,
                        barbell_weight_included=row.get("barbell_weight_included", "true").lower() == "true",
                        set_number=int(row["set_number"]) if row.get("set_number") else 1,
                        reps=int(row["reps"]) if row.get("reps") else 0,
                        rir=float(row["rir"]) if row.get("rir") else None,
                        rpe=float(row["rpe"]) if row.get("rpe") else None,
                        calculated_volume=float(row["calculated_volume"]) if row.get("calculated_volume") else 0.0,
                        estimated_1rm=float(row["estimated_1rm"]) if row.get("estimated_1rm") else 0.0,
                        notes=row.get("notes")
                    )
                    session.add(db_row)
                    
        # 2. Sync cardio
        cardio_csv = os.path.join(TEMPLATES_DIR, "cardio.csv")
        if os.path.exists(cardio_csv):
            with open(cardio_csv, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if not row.get("date"):
                        continue
                    db_row = CardioSession(
                        date=datetime.strptime(row["date"], "%Y-%m-%d").date(),
                        activity_type=row["activity_type"],
                        duration_minutes=float(row["duration_minutes"]) if row.get("duration_minutes") else 0.0,
                        distance_km=float(row["distance_km"]) if row.get("distance_km") else None,
                        avg_heart_rate=int(row["avg_heart_rate"]) if row.get("avg_heart_rate") else None,
                        calories_burned=float(row["calories_burned"]) if row.get("calories_burned") else None,
                        notes=row.get("notes")
                    )
                    session.add(db_row)
                    
        # 3. Sync metrics
        metrics_csv = os.path.join(TEMPLATES_DIR, "daily_metrics.csv")
        if os.path.exists(metrics_csv):
            with open(metrics_csv, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if not row.get("date"):
                        continue
                    
                    # Construct metrics model
                    db_row = DailyMetric(
                        date=datetime.strptime(row["date"], "%Y-%m-%d").date(),
                        morning_weight_kg=float(row["morning_weight_kg"]) if row.get("morning_weight_kg") else None,
                        steps=int(row["steps"]) if row.get("steps") else None,
                        sleep_hours=float(row["sleep_hours"]) if row.get("sleep_hours") else None,
                        sleep_score=int(row["sleep_score"]) if row.get("sleep_score") else None,
                        resting_heart_rate=int(row["resting_heart_rate"]) if row.get("resting_heart_rate") else None,
                        
                        neck_cm=float(row["neck_cm"]) if row.get("neck_cm") else None,
                        chest_cm=float(row["chest_cm"]) if row.get("chest_cm") else None,
                        waist_cm=float(row["waist_cm"]) if row.get("waist_cm") else None,
                        hips_cm=float(row["hips_cm"]) if row.get("hips_cm") else None,
                        bicep_l_cm=float(row["bicep_l_cm"]) if row.get("bicep_l_cm") else None,
                        bicep_r_cm=float(row["bicep_r_cm"]) if row.get("bicep_r_cm") else None,
                        thigh_l_cm=float(row["thigh_l_cm"]) if row.get("thigh_l_cm") else None,
                        thigh_r_cm=float(row["thigh_r_cm"]) if row.get("thigh_r_cm") else None,
                        calf_l_cm=float(row["calf_l_cm"]) if row.get("calf_l_cm") else None,
                        calf_r_cm=float(row["calf_r_cm"]) if row.get("calf_r_cm") else None,
                        notes=row.get("notes")
                    )
                    session.add(db_row)
                    
        session.commit()
    print("CSV data cache successfully synced to Database.")

def write_db_to_csvs():
    """Export all database entries back to standard CSV files, securing our offline logs."""
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    with Session(engine) as session:
        # 1. Export workouts
        workouts = session.exec(select(WorkoutSet).order_by(WorkoutSet.date.desc(), WorkoutSet.time.desc())).all()
        w_path = os.path.join(TEMPLATES_DIR, "workouts.csv")
        w_headers = ["date","time","exercise_name","equipment_type","weight","barbell_weight_included","set_number","reps","rir","rpe","calculated_volume","estimated_1rm","notes"]
        with open(w_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(w_headers)
            for w in workouts:
                writer.writerow([
                    w.date.strftime("%Y-%m-%d"), w.time, w.exercise_name, w.equipment_type,
                    w.weight, str(w.barbell_weight_included).lower(), w.set_number, w.reps,
                    w.rir if w.rir is not None else "", w.rpe if w.rpe is not None else "",
                    w.calculated_volume if w.calculated_volume is not None else "",
                    w.estimated_1rm if w.estimated_1rm is not None else "",
                    w.notes or ""
                ])
                
        # 2. Export cardio
        cardio = session.exec(select(CardioSession).order_by(CardioSession.date.desc())).all()
        c_path = os.path.join(TEMPLATES_DIR, "cardio.csv")
        c_headers = ["date","activity_type","duration_minutes","distance_km","avg_heart_rate","calories_burned","notes"]
        with open(c_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(c_headers)
            for c in cardio:
                writer.writerow([
                    c.date.strftime("%Y-%m-%d"), c.activity_type, c.duration_minutes,
                    c.distance_km if c.distance_km is not None else "",
                    c.avg_heart_rate if c.avg_heart_rate is not None else "",
                    c.calories_burned if c.calories_burned is not None else "",
                    c.notes or ""
                ])
                
        # 3. Export metrics
        metrics = session.exec(select(DailyMetric).order_by(DailyMetric.date.desc())).all()
        m_path = os.path.join(TEMPLATES_DIR, "daily_metrics.csv")
        m_headers = ["date","morning_weight_kg","steps","sleep_hours","sleep_score","resting_heart_rate",
                     "neck_cm","chest_cm","waist_cm","hips_cm","bicep_l_cm","bicep_r_cm","thigh_l_cm","thigh_r_cm","calf_l_cm","calf_r_cm","notes"]
        with open(m_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(m_headers)
            for m in metrics:
                writer.writerow([
                    m.date.strftime("%Y-%m-%d"),
                    m.morning_weight_kg if m.morning_weight_kg is not None else "",
                    m.steps if m.steps is not None else "",
                    m.sleep_hours if m.sleep_hours is not None else "",
                    m.sleep_score if m.sleep_score is not None else "",
                    m.resting_heart_rate if m.resting_heart_rate is not None else "",
                    m.neck_cm if m.neck_cm is not None else "",
                    m.chest_cm if m.chest_cm is not None else "",
                    m.waist_cm if m.waist_cm is not None else "",
                    m.hips_cm if m.hips_cm is not None else "",
                    m.bicep_l_cm if m.bicep_l_cm is not None else "",
                    m.bicep_r_cm if m.bicep_r_cm is not None else "",
                    m.thigh_l_cm if m.thigh_l_cm is not None else "",
                    m.thigh_r_cm if m.thigh_r_cm is not None else "",
                    m.calf_l_cm if m.calf_l_cm is not None else "",
                    m.calf_r_cm if m.calf_r_cm is not None else "",
                    m.notes or ""
                ])
    print("Database cache successfully flushed back to local CSV files.")
