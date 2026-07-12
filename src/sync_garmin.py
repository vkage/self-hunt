#!/usr/bin/env python3
"""
sync_garmin.py - Optional background sync daemon for Garmin Connect metrics.
Uses 'garth' to retrieve steps, resting heart rate, sleep duration, and sleep score.
"""
import os
import sys
import json
import garth
from datetime import date, timedelta
from dotenv import load_dotenv

# Ensure we can import from src
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.app.models import DailyMetric
from src.app.database import engine, init_db, write_db_to_csvs
from sqlmodel import Session, select

load_dotenv()

SETTINGS_FILE = "settings.json"
GARMIN_SESSION_DIR = ".garth_session"

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"garmin": {"sync_enabled": False, "sync_frequency": "manual"}}

def sync_garmin_data():
    settings = load_settings()
    garmin_config = settings.get("garmin", {})
    
    # 1. Check if Garmin sync is enabled
    if not garmin_config.get("sync_enabled", False):
        print("Garmin sync is disabled in settings.json. Skipping.")
        return
        
    # 2. Check credentials
    email = os.getenv("GARMIN_EMAIL")
    password = os.getenv("GARMIN_PASSWORD")
    if not email or not password:
        print("Warning: Garmin Connect credentials missing in .env. Skipping sync.")
        return
        
    print(f"Initializing Garmin Connect sync for {email}...")
    
    # 3. Authenticate with garth (using session caching to prevent logins lock)
    os.makedirs(GARMIN_SESSION_DIR, exist_ok=True)
    try:
        garth.configure(domain="garmin.com")
        if os.path.exists(os.path.join(GARMIN_SESSION_DIR, "oauth2_token.json")):
            print("Loading cached Garmin session...")
            garth.load(GARMIN_SESSION_DIR)
        else:
            print("Logging in to Garmin Connect...")
            garth.login(email, password)
            garth.save(GARMIN_SESSION_DIR)
            print("Session cached successfully.")
    except Exception as e:
        print(f"Error authenticating with Garmin Connect: {e}")
        print("Continuing with manual tracking modes.")
        return

    # 4. Sync last 7 days of metrics (to cover any backlog)
    today = date.today()
    init_db()
    
    with Session(engine) as session:
        for i in range(7):
            target_date = today - timedelta(days=i)
            date_str = target_date.strftime("%Y-%m-%d")
            print(f"Fetching metrics for {date_str}...")
            
            try:
                # Fetch User Summary Proxy (contains steps, RHR, etc.)
                summary_url = f"https://connect.garmin.com/modern/proxy/usersummary-service/usersummary/daily/{date_str}"
                summary = garth.client.request("GET", summary_url).json()
                
                steps = summary.get("totalSteps")
                rhr = summary.get("restingHeartRate")
                
                # Fetch Sleep Summary Proxy
                sleep_url = f"https://connect.garmin.com/modern/proxy/wellness-service/wellness/dailySleepSummaryByDate?date={date_str}"
                sleep_res = garth.client.request("GET", sleep_url).json()
                
                sleep_hours = None
                sleep_score = None
                
                if sleep_res and isinstance(sleep_res, list) and len(sleep_res) > 0:
                    sleep_item = sleep_res[0]
                    # sleepTimeInSeconds is sleep duration
                    sleep_sec = sleep_item.get("sleepTimeInSeconds", 0)
                    if sleep_sec > 0:
                        sleep_hours = round(sleep_sec / 3600.0, 2)
                    sleep_score = sleep_item.get("sleepQualityRatingValue") # sleep score (1-100)
                
                # If no steps or weight found, check if we need to write anything
                if steps is None and rhr is None and sleep_hours is None:
                    print(f"No Garmin data available for {date_str}. Skipping.")
                    continue
                
                # Retrieve existing metric or create new one
                db_metric = session.exec(select(DailyMetric).where(DailyMetric.date == target_date)).first()
                if db_metric:
                    # Update fields that were fetched
                    if steps is not None:
                        db_metric.steps = steps
                    if rhr is not None:
                        db_metric.resting_heart_rate = rhr
                    if sleep_hours is not None:
                        db_metric.sleep_hours = sleep_hours
                    if sleep_score is not None:
                        db_metric.sleep_score = sleep_score
                    print(f"Updated metrics in database for {date_str}.")
                else:
                    db_metric = DailyMetric(
                        date=target_date,
                        steps=steps,
                        resting_heart_rate=rhr,
                        sleep_hours=sleep_hours,
                        sleep_score=sleep_score
                    )
                    session.add(db_metric)
                    print(f"Created new metrics entry for {date_str}.")
                    
                session.commit()
                
            except Exception as e:
                print(f"Error syncing date {date_str} from Garmin: {e}")
                
        # Flush database to offline CSV logs
        try:
            write_db_to_csvs()
        except Exception as e:
            print(f"Failed to flush to CSV: {e}")
            
    print("Garmin Connect synchronization finished.")

if __name__ == "__main__":
    sync_garmin_data()
