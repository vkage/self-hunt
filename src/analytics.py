#!/usr/bin/env python3
"""
analytics.py - Analytics engine for selfhunt.
Computes weekly metric trends, exercise volume progression, 1RM, and correlations.
"""
import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

TEMPLATES_DIR = "templates"

def load_dataframes():
    """Load workouts, cardio, and metrics into clean Pandas DataFrames."""
    w_path = os.path.join(TEMPLATES_DIR, "workouts.csv")
    c_path = os.path.join(TEMPLATES_DIR, "cardio.csv")
    m_path = os.path.join(TEMPLATES_DIR, "daily_metrics.csv")

    w_df = pd.read_csv(w_path) if os.path.exists(w_path) else pd.DataFrame()
    c_df = pd.read_csv(c_path) if os.path.exists(c_path) else pd.DataFrame()
    m_df = pd.read_csv(m_path) if os.path.exists(m_path) else pd.DataFrame()

    # Parse dates
    for df in [w_df, c_df, m_df]:
        if not df.empty and 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])

    return w_df, c_df, m_df

def get_weekly_health_summary(m_df):
    """
    Summarize daily weight, steps, and sleep aggregated by calendar week.
    Calculates weekly weight deltas (weekly progress).
    """
    if m_df.empty:
        return pd.DataFrame()
        
    df = m_df.copy().sort_values('date')
    # Group by calendar week (Monday to Sunday)
    df['week_start'] = df['date'] - pd.to_timedelta(df['date'].dt.weekday, unit='D')
    
    weekly = df.groupby('week_start').agg(
        avg_weight=('morning_weight_kg', 'mean'),
        total_steps=('steps', 'sum'),
        avg_sleep_hours=('sleep_hours', 'mean'),
        avg_sleep_score=('sleep_score', 'mean'),
        avg_rhr=('resting_heart_rate', 'mean'),
        days_logged=('date', 'count')
    ).reset_index()
    
    # Calculate weekly weight delta (rate of weight loss/gain)
    weekly['weight_delta'] = weekly['avg_weight'].diff()
    
    return weekly

def get_strength_progression(w_df, exercise_name=None):
    """
    Track total volume and max estimated 1RM per workout session.
    If exercise_name is specified, filters by that lift.
    """
    if w_df.empty:
        return pd.DataFrame()
        
    df = w_df.copy()
    if exercise_name:
        df = df[df['exercise_name'].str.lower() == exercise_name.lower()]
        
    if df.empty:
        return pd.DataFrame()
        
    # Group by date and exercise to calculate daily statistics
    session_summary = df.groupby(['date', 'exercise_name']).agg(
        total_volume=('calculated_volume', 'sum'),
        max_weight=('weight', 'max'),
        max_1rm=('estimated_1rm', 'max'),
        sets_performed=('set_number', 'count'),
        avg_rir=('rir', 'mean'),
        avg_rpe=('rpe', 'mean')
    ).reset_index().sort_values('date')
    
    return session_summary

def get_cardio_stats(c_df):
    """Group cardio sessions by activity type to show overall summary statistics."""
    if c_df.empty:
        return pd.DataFrame()
        
    df = c_df.copy()
    summary = df.groupby('activity_type').agg(
        total_sessions=('date', 'count'),
        total_duration_mins=('duration_minutes', 'sum'),
        total_distance_km=('distance_km', 'sum'),
        avg_hr=('avg_heart_rate', 'mean'),
        total_calories=('calories_burned', 'sum')
    ).reset_index()
    
    return summary

def get_correlations(w_df, m_df):
    """
    Find correlations between daily sleep quality, steps, and lifting performance.
    """
    if w_df.empty or m_df.empty:
        return {}
        
    # Group workouts by date to get daily workout metrics
    daily_w = w_df.groupby('date').agg(
        avg_rpe=('rpe', 'mean'),
        avg_rir=('rir', 'mean'),
        max_1rm=('estimated_1rm', 'max'),
        total_lift_volume=('calculated_volume', 'sum')
    ).reset_index()
    
    # Merge with daily metrics
    merged = pd.merge(daily_w, m_df, on='date', how='inner')
    if len(merged) < 3:
        return {"message": "Not enough overlapping data points to run correlation analysis (need >= 3 days)."}
        
    # Calculate Pearson Correlation coefficients
    corr_matrix = merged[['sleep_hours', 'sleep_score', 'steps', 'avg_rpe', 'avg_rir', 'max_1rm']].corr()
    
    insights = []
    
    # Correlation between sleep score and lifting intensity (RPE/RIR)
    if 'sleep_score' in corr_matrix.index and 'avg_rir' in corr_matrix.columns:
        sleep_rir_corr = corr_matrix.loc['sleep_score', 'avg_rir']
        if pd.notna(sleep_rir_corr):
            if sleep_rir_corr > 0.3:
                insights.append(f"Strong positive correlation ({sleep_rir_corr:.2f}) between sleep score and RIR: Higher sleep scores correlate with more reps left in reserve (feeling stronger).")
            elif sleep_rir_corr < -0.3:
                insights.append(f"Negative correlation ({sleep_rir_corr:.2f}) between sleep score and RIR: Better sleep correlates with pushing closer to failure.")
                
    # Correlation between sleep hours and workout volume
    if 'sleep_hours' in corr_matrix.index and 'max_1rm' in corr_matrix.columns:
        sleep_1rm_corr = corr_matrix.loc['sleep_hours', 'max_1rm']
        if pd.notna(sleep_1rm_corr) and abs(sleep_1rm_corr) > 0.25:
            direction = "positive" if sleep_1rm_corr > 0 else "negative"
            insights.append(f"Sleep duration has a {direction} correlation ({sleep_1rm_corr:.2f}) with peak daily estimated 1RM.")
            
    return {
        "correlation_matrix": corr_matrix.to_dict(),
        "insights": insights
    }

if __name__ == "__main__":
    print("Testing analytics engine on local worklogs...")
    try:
        w, c, m = load_dataframes()
        
        print("\n--- Weekly Progress Summary ---")
        w_summary = get_weekly_health_summary(m)
        print(w_summary)
        
        print("\n--- Strength Progress (Bench Press) ---")
        bench_progress = get_strength_progression(w, "Bench Press")
        print(bench_progress)
        
        print("\n--- Health Correlations ---")
        corrs = get_correlations(w, m)
        print("Insights found:")
        for ins in corrs.get("insights", ["None yet (insufficient data)"]):
            print(" -", ins)
            
    except Exception as e:
        print("Test failed:", e)
