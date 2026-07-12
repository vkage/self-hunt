#!/usr/bin/env python3
"""
mcp_server.py - Zero-dependency Model Context Protocol (MCP) server for selfhunt.
Communicates via JSON-RPC over stdin/stdout (stdio protocol).
"""
import sys
import os
import json
import traceback
from datetime import date, datetime
from typing import Dict, Any, List

# Ensure we can import from src
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.app.models import WorkoutSet, CardioSession, DailyMetric
from src.app.database import engine, init_db, sync_csvs_to_db, write_db_to_csvs
from sqlmodel import Session, select

# Initialize database on start
init_db()
try:
    sync_csvs_to_db()
except Exception:
    pass

# Helper function to send JSON-RPC responses to stdout
def send_response(response_id: Any, result: Any = None, error: Any = None):
    response = {"jsonrpc": "2.0"}
    if response_id is not None:
        response["id"] = response_id
        
    if error is not None:
        response["error"] = error
    else:
        response["result"] = result
        
    sys.stdout.write(json.dumps(response) + "\n")
    sys.stdout.flush()

# Define the tools we expose to the LLM client
TOOLS_LIST = [
    {
        "name": "get_workout_history",
        "description": "Retrieve recent workout resistance training sets (sorted by date newest first).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Maximum number of sets to return. Defaults to 20.", "default": 20}
            }
        }
    },
    {
        "name": "log_workout_set",
        "description": "Log a single set of a resistance training exercise. Automatically calculates volume and estimated 1RM.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "exercise_name": {"type": "string", "description": "Name of the exercise (e.g., Bench Press)"},
                "equipment_type": {"type": "string", "enum": ["barbell", "dumbbell", "kettlebell", "bodyweight", "cable", "machine"]},
                "weight": {"type": "number", "description": "Weight lifted in kg or lbs"},
                "reps": {"type": "integer", "description": "Number of repetitions performed"},
                "rir": {"type": "number", "description": "Reps in Reserve (0.0 to 5.0). Optional."},
                "rpe": {"type": "number", "description": "Rate of Perceived Exertion (5.0 to 10.0). Optional."},
                "notes": {"type": "string", "description": "Optional notes/comments."}
            },
            "required": ["exercise_name", "equipment_type", "weight", "reps"]
        }
    },
    {
        "name": "get_cardio_sessions",
        "description": "Retrieve recent logged cardiovascular workout sessions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max sessions to return. Defaults to 15.", "default": 15}
            }
        }
    },
    {
        "name": "log_cardio_session",
        "description": "Log a cardivascular activity.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "activity_type": {"type": "string", "description": "Type of activity (e.g., Running, Cycling, Swimming)"},
                "duration_minutes": {"type": "number", "description": "Duration in minutes"},
                "distance_km": {"type": "number", "description": "Optional distance in km/miles"},
                "avg_heart_rate": {"type": "integer", "description": "Optional average heart rate"},
                "calories_burned": {"type": "number", "description": "Optional calories burned"},
                "notes": {"type": "string", "description": "Optional comments."}
            },
            "required": ["activity_type", "duration_minutes"]
        }
    },
    {
        "name": "get_daily_metrics",
        "description": "Retrieve daily health logs and biometric measurements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max entries to return. Defaults to 15.", "default": 15}
            }
        }
    },
    {
        "name": "log_daily_metrics",
        "description": "Log or update weight, steps, sleep, resting heart rate, and body measurements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "morning_weight_kg": {"type": "number", "description": "Morning weight in kg"},
                "steps": {"type": "integer", "description": "Daily steps count"},
                "sleep_hours": {"type": "number", "description": "Sleep duration in hours"},
                "sleep_score": {"type": "integer", "description": "Sleep score (1-100)"},
                "resting_heart_rate": {"type": "integer", "description": "Resting heart rate in bpm"},
                "waist_cm": {"type": "number", "description": "Waist measurement in cm"},
                "bicep_l_cm": {"type": "number", "description": "Left bicep measurement in cm"},
                "bicep_r_cm": {"type": "number", "description": "Right bicep measurement in cm"},
                "notes": {"type": "string", "description": "Optional health notes."}
            }
        }
    },
    {
        "name": "trigger_pdf_build",
        "description": "Trigger the printable PDF file generation compiling all active logs.",
        "inputSchema": {"type": "object", "properties": {}}
    },
    {
        "name": "trigger_excel_build",
        "description": "Trigger the live Excel log generation compiling all CSV metrics.",
        "inputSchema": {"type": "object", "properties": {}}
    }
]

# Core Tool Executors

def exec_get_workout_history(arguments: Dict[str, Any]) -> str:
    limit = arguments.get("limit", 20)
    with Session(engine) as session:
        results = session.exec(select(WorkoutSet).order_by(WorkoutSet.date.desc(), WorkoutSet.time.desc()).limit(limit)).all()
        if not results:
            return "No workouts found."
        
        output = ["Recent Workouts:"]
        for r in results:
            rir_str = f"RIR {r.rir}" if r.rir is not None else f"RPE {r.rpe}" if r.rpe is not None else "No RPE/RIR"
            output.append(f"- {r.date} {r.time}: {r.exercise_name} ({r.equipment_type}) - {r.weight}kg x {r.reps} reps ({rir_str}) [Vol: {r.calculated_volume}kg, 1RM Est: {r.estimated_1rm}kg]. Notes: {r.notes or ''}")
        return "\n".join(output)

def exec_log_workout_set(arguments: Dict[str, Any]) -> str:
    exercise_name = arguments["exercise_name"]
    equipment_type = arguments["equipment_type"]
    weight = float(arguments["weight"])
    reps = int(arguments["reps"])
    rir = arguments.get("rir")
    rpe = arguments.get("rpe")
    notes = arguments.get("notes")

    # Calculations
    vol = weight * reps
    one_rm = weight * (1 + reps / 30.0) if reps > 1 else weight
    
    if rir is not None and rpe is None:
        rpe = 10.0 - rir
    elif rpe is not None and rir is None:
        rir = 10.0 - rpe

    with Session(engine) as session:
        # Determine set number by counting sets of same exercise today
        today = date.today()
        existing_sets = session.exec(select(WorkoutSet).where(WorkoutSet.date == today).where(WorkoutSet.exercise_name == exercise_name)).all()
        set_number = len(existing_sets) + 1

        new_set = WorkoutSet(
            date=today,
            time=datetime.now().strftime("%H:%M"),
            exercise_name=exercise_name,
            equipment_type=equipment_type,
            weight=weight,
            barbell_weight_included=equipment_type == "barbell",
            set_number=set_number,
            reps=reps,
            rir=rir,
            rpe=rpe,
            calculated_volume=vol,
            estimated_1rm=round(one_rm, 2),
            notes=notes
        )
        session.add(new_set)
        session.commit()
        write_db_to_csvs()
        
    return f"Successfully logged set {set_number} for {exercise_name}: {weight}kg x {reps} reps (RIR: {rir if rir is not None else 'N/A'})."

def exec_get_cardio_sessions(arguments: Dict[str, Any]) -> str:
    limit = arguments.get("limit", 15)
    with Session(engine) as session:
        results = session.exec(select(CardioSession).order_by(CardioSession.date.desc()).limit(limit)).all()
        if not results:
            return "No cardio sessions found."
        
        output = ["Recent Cardio Sessions:"]
        for r in results:
            output.append(f"- {r.date}: {r.activity_type} - {r.duration_minutes} mins, {r.distance_km or 0} km, Avg HR: {r.avg_heart_rate or 'N/A'} bpm, Calories: {r.calories_burned or 'N/A'}. Notes: {r.notes or ''}")
        return "\n".join(output)

def exec_log_cardio_session(arguments: Dict[str, Any]) -> str:
    activity_type = arguments["activity_type"]
    duration = float(arguments["duration_minutes"])
    distance = arguments.get("distance_km")
    hr = arguments.get("avg_heart_rate")
    calories = arguments.get("calories_burned")
    notes = arguments.get("notes")

    with Session(engine) as session:
        new_session = CardioSession(
            date=date.today(),
            activity_type=activity_type,
            duration_minutes=duration,
            distance_km=distance,
            avg_heart_rate=hr,
            calories_burned=calories,
            notes=notes
        )
        session.add(new_session)
        session.commit()
        write_db_to_csvs()
        
    return f"Successfully logged cardio session: {activity_type} for {duration} mins."

def exec_get_daily_metrics(arguments: Dict[str, Any]) -> str:
    limit = arguments.get("limit", 15)
    with Session(engine) as session:
        results = session.exec(select(DailyMetric).order_by(DailyMetric.date.desc()).limit(limit)).all()
        if not results:
            return "No daily metrics found."
            
        output = ["Recent Daily Metrics:"]
        for r in results:
            m_str = f"Weight: {r.morning_weight_kg or 'N/A'}kg, Steps: {r.steps or 'N/A'}, Sleep: {r.sleep_hours or 'N/A'}h (Score: {r.sleep_score or 'N/A'})"
            if r.waist_cm:
                m_str += f", Waist: {r.waist_cm}cm, Biceps: L {r.bicep_l_cm or 'N/A'}/R {r.bicep_r_cm or 'N/A'}cm"
            output.append(f"- {r.date}: {m_str}. Notes: {r.notes or ''}")
        return "\n".join(output)

def exec_log_daily_metrics(arguments: Dict[str, Any]) -> str:
    today = date.today()
    with Session(engine) as session:
        existing = session.exec(select(DailyMetric).where(DailyMetric.date == today)).first()
        if existing:
            # Merge updates
            for k, v in arguments.items():
                setattr(existing, k, v)
            session.add(existing)
            msg = "Updated daily metrics entry for today."
        else:
            new_metric = DailyMetric(
                date=today,
                morning_weight_kg=arguments.get("morning_weight_kg"),
                steps=arguments.get("steps"),
                sleep_hours=arguments.get("sleep_hours"),
                sleep_score=arguments.get("sleep_score"),
                resting_heart_rate=arguments.get("resting_heart_rate"),
                waist_cm=arguments.get("waist_cm"),
                bicep_l_cm=arguments.get("bicep_l_cm"),
                bicep_r_cm=arguments.get("bicep_r_cm"),
                notes=arguments.get("notes")
            )
            session.add(new_metric)
            msg = "Created new daily metrics entry for today."
            
        session.commit()
        write_db_to_csvs()
        
    return f"{msg} Weight: {arguments.get('morning_weight_kg')}kg, Steps: {arguments.get('steps')}."

def exec_trigger_pdf_build() -> str:
    # Call standard script
    import subprocess
    res = subprocess.run([sys.executable, "src/pdf_generator.py"], capture_output=True, text=True)
    if res.returncode == 0:
        return "Printable PDF selfhunt_worklog.pdf generated successfully."
    else:
        return f"PDF compilation failed: {res.stderr}"

def exec_trigger_excel_build() -> str:
    import subprocess
    res = subprocess.run([sys.executable, "src/to_excel.py"], capture_output=True, text=True)
    if res.returncode == 0:
        return "Excel workbook selfhunt_worklog.xlsx generated successfully."
    else:
        return f"Excel compilation failed: {res.stderr}"

# Stdio JSON-RPC Loop

def main():
    # Read line-by-line from stdin
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break # EOF reached, server exiting
                
            request = json.loads(line.strip())
            
            # Verify JSON-RPC version
            if request.get("jsonrpc") != "2.0":
                continue
                
            method = request.get("method")
            req_id = request.get("id")
            
            if method == "initialize":
                result = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "selfhunt-mcp-server",
                        "version": "1.0.0"
                    }
                }
                send_response(req_id, result=result)
                
            elif method == "tools/list":
                send_response(req_id, result={"tools": TOOLS_LIST})
                
            elif method == "tools/call":
                params = request.get("params", {})
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
                
                # Execute mapped tools
                output_text = ""
                if tool_name == "get_workout_history":
                    output_text = exec_get_workout_history(arguments)
                elif tool_name == "log_workout_set":
                    output_text = exec_log_workout_set(arguments)
                elif tool_name == "get_cardio_sessions":
                    output_text = exec_get_cardio_sessions(arguments)
                elif tool_name == "log_cardio_session":
                    output_text = exec_log_cardio_session(arguments)
                elif tool_name == "get_daily_metrics":
                    output_text = exec_get_daily_metrics(arguments)
                elif tool_name == "log_daily_metrics":
                    output_text = exec_log_daily_metrics(arguments)
                elif tool_name == "trigger_pdf_build":
                    output_text = exec_trigger_pdf_build()
                elif tool_name == "trigger_excel_build":
                    output_text = exec_trigger_excel_build()
                else:
                    send_response(req_id, error={"code": -32601, "message": f"Method not found: {tool_name}"})
                    continue
                    
                result = {
                    "content": [
                        {
                            "type": "text",
                            "text": output_text
                        }
                    ]
                }
                send_response(req_id, result=result)
                
            else:
                # Unsupported method
                send_response(req_id, error={"code": -32601, "message": f"Method not found: {method}"})
                
        except json.JSONDecodeError:
            send_response(None, error={"code": -32700, "message": "Parse error"})
        except Exception as e:
            # Catch server errors
            err_msg = f"Server internal error: {str(e)}\n{traceback.format_exc()}"
            send_response(None, error={"code": -32603, "message": err_msg})

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
