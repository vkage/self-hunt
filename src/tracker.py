#!/usr/bin/env python3
"""
tracker.py - Local CLI tool to track workouts, cardio, and health metrics for selfhunt.
"""
import os
import sys
import json
import csv
from datetime import datetime

SETTINGS_FILE = "settings.json"
TEMPLATES_DIR = "templates"

def load_settings():
    """Load settings.json, falling back to defaults if not found."""
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {SETTINGS_FILE}: {e}. Using defaults.")
    
    # Defaults
    return {
        "units": {"weight": "kg", "distance": "km", "measurements": "cm"},
        "intensity": {"metric": "RIR", "allow_switch": True},
        "pdf": {"engine": "reportlab"}
    }

def get_csv_path(filename):
    """Retrieve absolute/relative path of the target CSV file."""
    # Place CSV files under templates directory for now as local data storage
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    return os.path.join(TEMPLATES_DIR, filename)

def append_to_csv(filename, row_dict):
    """Append a dictionary row to the target CSV file, ensuring headers match."""
    filepath = get_csv_path(filename)
    file_exists = os.path.exists(filepath)
    
    # Headers logic
    headers = list(row_dict.keys())
    
    # If file exists, check if headers match
    if file_exists:
        try:
            with open(filepath, "r", newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                existing_headers = next(reader, None)
                if existing_headers:
                    # Filter row_dict to match existing headers
                    headers = existing_headers
        except Exception:
            pass

    # Ensure all header keys are present in row_dict
    row_data = [row_dict.get(h, "") for h in headers]
    
    with open(filepath, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(headers)
        writer.writerow(row_data)
    print(f"Successfully saved log to {filepath}")

def log_workout(settings):
    """Interactive CLI flow for resistance training logs."""
    print("\n--- Log Workout Set ---")
    
    # Date & Time defaults
    now = datetime.now()
    date_str = input(f"Date [{now.strftime('%Y-%m-%d')}]: ").strip() or now.strftime("%Y-%m-%d")
    time_str = input(f"Time [{now.strftime('%H:%M')}]: ").strip() or now.strftime("%H:%M")
    
    exercise_name = input("Exercise Name (e.g., Bench Press): ").strip()
    if not exercise_name:
        print("Exercise name is required.")
        return

    # Equipment selection
    equip_opts = ["barbell", "dumbbell", "kettlebell", "bodyweight", "cable", "machine"]
    print("Equipment Type options:")
    for idx, opt in enumerate(equip_opts, 1):
        print(f"  {idx}. {opt}")
    equip_choice = input("Select equipment [1]: ").strip()
    try:
        equipment_type = equip_opts[int(equip_choice) - 1] if equip_choice else "barbell"
    except (ValueError, IndexError):
        equipment_type = "barbell"

    # Barbell weight consideration
    barbell_included = "false"
    if equipment_type == "barbell":
        inc_bar = input("Is the barbell weight included in the total weight? (y/n) [y]: ").strip().lower()
        barbell_included = "true" if inc_bar != "n" else "false"

    weight_unit = settings["units"]["weight"]
    try:
        weight = float(input(f"Weight ({weight_unit}): ").strip())
    except ValueError:
        print("Invalid weight. Must be a decimal number.")
        return

    try:
        reps = int(input("Reps: ").strip())
    except ValueError:
        print("Invalid reps. Must be an integer.")
        return

    # RIR / RPE logging
    preferred_metric = settings["intensity"]["metric"]
    rir_val = ""
    rpe_val = ""
    
    if preferred_metric == "RIR":
        rir_input = input("RIR (Reps in Reserve, e.g. 2): ").strip()
        if rir_input:
            try:
                rir_val = float(rir_input)
                rpe_val = 10.0 - rir_val
            except ValueError:
                pass
    else:
        rpe_input = input("RPE (Rate of Perceived Exertion, 1-10): ").strip()
        if rpe_input:
            try:
                rpe_val = float(rpe_input)
                rir_val = 10.0 - rpe_val
            except ValueError:
                pass

    # Calculations
    calculated_volume = weight * reps
    # Epley 1RM formula
    estimated_1rm = weight * (1 + reps / 30.0) if reps > 1 else weight

    notes = input("Notes: ").strip()

    row = {
        "date": date_str,
        "time": time_str,
        "exercise_name": exercise_name,
        "equipment_type": equipment_type,
        "weight": weight,
        "barbell_weight_included": barbell_included,
        "set_number": 1, # Default placeholder, user can manually override or backend increments
        "reps": reps,
        "rir": rir_val,
        "rpe": rpe_val,
        "calculated_volume": calculated_volume,
        "estimated_1rm": round(estimated_1rm, 2),
        "notes": notes
    }
    
    # Prompt set number
    set_num_input = input("Set Number [1]: ").strip()
    if set_num_input:
        try:
            row["set_number"] = int(set_num_input)
        except ValueError:
            pass

    append_to_csv("workouts.csv", row)

def log_cardio():
    """Interactive CLI flow for cardiovascular activities."""
    print("\n--- Log Cardio Session ---")
    now = datetime.now()
    date_str = input(f"Date [{now.strftime('%Y-%m-%d')}]: ").strip() or now.strftime("%Y-%m-%d")
    
    activity_type = input("Activity (Running, Cycling, Swimming, Walking): ").strip()
    if not activity_type:
        print("Activity type required.")
        return
        
    try:
        duration = float(input("Duration (minutes): ").strip())
    except ValueError:
        print("Invalid duration.")
        return

    try:
        distance = float(input("Distance (km/miles): ").strip())
    except ValueError:
        distance = 0.0

    try:
        hr = int(input("Average Heart Rate (bpm): ").strip())
    except ValueError:
        hr = ""

    try:
        calories = float(input("Calories Burned: ").strip())
    except ValueError:
        calories = ""

    notes = input("Notes: ").strip()

    row = {
        "date": date_str,
        "activity_type": activity_type,
        "duration_minutes": duration,
        "distance_km": distance,
        "avg_heart_rate": hr,
        "calories_burned": calories,
        "notes": notes
    }
    append_to_csv("cardio.csv", row)

def log_metrics(settings):
    """Interactive CLI flow for health logs and measurements."""
    print("\n--- Log Daily Metrics & Measurements ---")
    now = datetime.now()
    date_str = input(f"Date [{now.strftime('%Y-%m-%d')}]: ").strip() or now.strftime("%Y-%m-%d")
    
    # Auto-detect if Sunday for body dimensions
    parsed_date = datetime.strptime(date_str, "%Y-%m-%d")
    is_sunday = (parsed_date.weekday() == 6) # 6 is Sunday in Python datetime (0=Monday)

    try:
        weight = float(input("Morning Weight (kg/lb): ").strip())
    except ValueError:
        weight = ""

    try:
        steps = int(input("Daily Steps: ").strip())
    except ValueError:
        steps = ""

    try:
        sleep = float(input("Sleep Duration (hours): ").strip())
    except ValueError:
        sleep = ""

    try:
        sleep_score = int(input("Sleep Score (1-100): ").strip())
    except ValueError:
        sleep_score = ""

    try:
        rhr = int(input("Resting Heart Rate (bpm): ").strip())
    except ValueError:
        rhr = ""

    row = {
        "date": date_str,
        "morning_weight_kg": weight,
        "steps": steps,
        "sleep_hours": sleep,
        "sleep_score": sleep_score,
        "resting_heart_rate": rhr,
        "notes": ""
    }

    # Sunday measurements
    m_unit = settings["units"]["measurements"]
    if is_sunday or input("Log Sunday body measurements? (y/n) [n]: ").strip().lower() == "y":
        print(f"\nEnter Body Measurements ({m_unit}):")
        measurements = ["neck_cm", "chest_cm", "waist_cm", "hips_cm", 
                        "bicep_l_cm", "bicep_r_cm", "thigh_l_cm", "thigh_r_cm", 
                        "calf_l_cm", "calf_r_cm"]
        for m in measurements:
            clean_name = m.replace("_cm", "").replace("_", " ").title()
            val = input(f"  {clean_name}: ").strip()
            row[m] = float(val) if val else ""
            
    row["notes"] = input("Notes: ").strip()
    append_to_csv("daily_metrics.csv", row)

def main():
    settings = load_settings()
    while True:
        print("\n==============================")
        print("    selfhunt Fitness Tracker  ")
        print("==============================")
        print("1. Log Workout Set")
        print("2. Log Cardio Session")
        print("3. Log Daily Metrics & Measurements")
        print("4. Exit")
        choice = input("Select an option: ").strip()
        
        if choice == "1":
            log_workout(settings)
        elif choice == "2":
            log_cardio()
        elif choice == "3":
            log_metrics(settings)
        elif choice == "4":
            print("Goodbye!")
            break
        else:
            print("Invalid choice, please select 1-4.")

if __name__ == "__main__":
    main()
