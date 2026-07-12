#!/usr/bin/env python3
"""
rag_system.py - Hybrid Retrieval-Augmented Generation (RAG) conversational agent.
Enables conversational queries over historical workouts, cardio, and health metrics.
"""
import os
import sys
import json
from typing import Dict, Any, List

# Ensure we can import from src
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.ai_client import HealthParser
from src.analytics import load_dataframes, get_weekly_health_summary, get_strength_progression, get_cardio_stats

class FitnessChatbot:
    """Conversational RAG agent that answers user questions using their fitness logs."""
    
    def __init__(self):
        # Initialize the swappable AI client
        self.parser = HealthParser()
        
    def _retrieve_relevant_context(self, query: str) -> str:
        """Query analysis and context retrieval from workouts, cardio, and health metrics."""
        w_df, c_df, m_df = load_dataframes()
        
        context_blocks = []
        query_lower = query.lower()
        
        # 1. Check for weight, steps, sleep, or biometric keywords
        if any(kw in query_lower for kw in ["weight", "step", "sleep", "rhr", "resting heart", "neck", "waist", "bicep", "chest", "thigh"]):
            context_blocks.append("### BIOMETRICS & DAILY HEALTH TRENDS")
            if not m_df.empty:
                # Get last 14 days of metrics
                recent_m = m_df.sort_values(by="date", ascending=False).head(14)
                context_blocks.append("Recent Daily Metrics (Last 14 days):")
                m_list = []
                for _, r in recent_m.iterrows():
                    row_str = f"- Date: {r['date'].strftime('%Y-%m-%d')} | Weight: {r['morning_weight_kg'] or 'N/A'}kg | Steps: {r['steps'] or 0} | Sleep: {r['sleep_hours'] or 'N/A'}h (Score: {r['sleep_score'] or 'N/A'})"
                    m_list.append(row_str)
                context_blocks.append("\n".join(m_list))
                
                # Get weekly summaries (rates of loss/gain)
                weekly = get_weekly_health_summary(m_df)
                if not weekly.empty:
                    context_blocks.append("\nWeekly Aggregates & Weight Deltas:")
                    w_list = []
                    for _, r in weekly.tail(6).iterrows():
                        delta_str = f"{r['weight_delta']:+.2f}kg" if not pd.isna(r['weight_delta']) else "N/A"
                        w_list.append(f"- Week Starting {r['week_start'].strftime('%Y-%m-%d')} | Avg Weight: {r['avg_weight']:.2f}kg (Change: {delta_str}) | Total Steps: {int(r['total_steps'])} | Avg Sleep: {r['avg_sleep_hours']:.1f}h")
                    context_blocks.append("\n".join(w_list))
            else:
                context_blocks.append("No biometric logs recorded.")
                
        # 2. Check for exercise strength progression
        # Extract exercise name if mentioned (rough check for common exercise names)
        potential_exercises = []
        if not w_df.empty:
            potential_exercises = w_df['exercise_name'].unique()
            
        found_exercises = [ex for ex in potential_exercises if ex.lower() in query_lower]
        # Fallback to key lifts check
        if not found_exercises:
            for lift in ["bench", "squat", "deadlift", "overhead press", "curl", "row"]:
                if lift in query_lower:
                    # Match exercise in dataset
                    matches = [ex for ex in potential_exercises if lift in ex.lower()]
                    found_exercises.extend(matches)
        
        # Deduplicate
        found_exercises = list(set(found_exercises))
        
        if found_exercises:
            context_blocks.append("\n### RESISTANCE TRAINING PROGRESSION")
            for ex in found_exercises:
                prog = get_strength_progression(w_df, ex)
                if not prog.empty:
                    context_blocks.append(f"Progression History for '{ex}':")
                    ex_list = []
                    # Show up to 10 entries for history
                    for _, r in prog.tail(10).iterrows():
                        ex_list.append(f"- Date: {r['date'].strftime('%Y-%m-%d')} | Sets: {r['sets_performed']} | Max Weight: {r['max_weight']}kg | Max Est. 1RM: {r['max_1rm']:.1f}kg | Daily Volume: {r['total_volume']:.1f}kg | Avg RIR: {r['avg_rir']:.1f}")
                    context_blocks.append("\n".join(ex_list))
        
        # 3. Check for cardio keywords
        if any(kw in query_lower for kw in ["run", "cardio", "cycle", "swim", "bike", "distance"]):
            context_blocks.append("\n### CARDIO SUMMARY STATISTICS")
            if not c_df.empty:
                c_stats = get_cardio_stats(c_df)
                if not c_stats.empty:
                    c_list = []
                    for _, r in c_stats.iterrows():
                        c_list.append(f"- Activity: {r['activity_type']} | Sessions: {r['total_sessions']} | Total Duration: {r['total_duration_mins']:.1f} mins | Total Distance: {r['total_distance_km']:.1f} km | Avg HR: {int(r['avg_hr']) if not pd.isna(r['avg_hr']) else 'N/A'} bpm")
                    context_blocks.append("\n".join(c_list))
            else:
                context_blocks.append("No cardio sessions recorded.")
                
        # 4. Default: Recent workouts list
        if not context_blocks:
            context_blocks.append("### RECENT LOGS SUMMARY")
            if not w_df.empty:
                context_blocks.append("Last 10 Workout Sets:")
                recent_sets = w_df.sort_values(by=['date', 'time'], ascending=False).head(10)
                s_list = []
                for _, r in recent_sets.iterrows():
                    rir_str = f"RIR {r['rir']}" if pd.notna(r['rir']) else f"RPE {r['rpe']}" if pd.notna(r['rpe']) else "No intensity metric"
                    s_list.append(f"- {r['date'].strftime('%Y-%m-%d')} | {r['exercise_name']} - {r['weight']}kg x {r['reps']} reps ({rir_str}) | Notes: {r['notes'] or ''}")
                context_blocks.append("\n".join(s_list))
                
            if not m_df.empty:
                recent_m = m_df.sort_values(by="date", ascending=False).head(5)
                context_blocks.append("\nLast 5 Days Metrics:")
                m_list = []
                for _, r in recent_m.iterrows():
                    m_list.append(f"- Date: {r['date'].strftime('%Y-%m-%d')} | Weight: {r['morning_weight_kg'] or 'N/A'}kg | Steps: {r['steps'] or 0} | Sleep: {r['sleep_hours'] or 'N/A'}h")
                context_blocks.append("\n".join(m_list))

        return "\n\n".join(context_blocks)

    def chat(self, user_question: str) -> str:
        """Process user message, retrieve log context, and return LLM response."""
        context = self._retrieve_relevant_context(user_question)
        
        system_prompt = """
You are an advanced health and fitness AI coach for 'selfhunt'.
You are chatting with the user about their gym workouts, cardio, weight change, sleep, and step counts.
You have access to their local logs context below. Use it to answer their questions accurately.

Guidelines:
1. Be specific and data-driven. Reference dates, weights, reps, steps, and deltas when discussing progress.
2. If the user asks about progress, show progression paths (e.g. 'Your estimated 1RM Bench Press increased from 80kg to 93kg between July 1st and July 12th').
3. Keep your advice supportive, motivating, and scientifically grounded (focus on progressive overload, sleep consistency, recovery RIR/RPE ranges, etc.).
4. Do not make up metrics. If the context does not contain the data needed to answer a question, state that you do not have logs for it.
"""
        prompt = f"""
Fitness Log Context:
{context}

User Question: {user_question}
"""
        try:
            # We call the provider's generate_json method or standard generation if it's text.
            # To leverage the generic wrapper, let's execute the query.
            # Since the generate_json method returns JSON, let's write a simple method in the provider
            # or just call completions.
            provider = self.parser.provider
            
            # Since our provider has chat interface capabilities, let's implement standard chat text request:
            if hasattr(provider, "client") and hasattr(provider.client, "chat"):
                # OpenAI or OpenAI compatible
                response = provider.client.chat.completions.create(
                    model=provider.model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt}
                    ]
                )
                return response.choices[0].message.content
            elif hasattr(provider, "client") and hasattr(provider.client, "GenerativeModel"):
                # Gemini
                model = provider.client.GenerativeModel(
                    model_name=provider.model_name,
                    system_instruction=system_prompt
                )
                response = model.generate_content(prompt)
                return response.text
            else:
                return "AI provider configuration mismatch. Check settings.json."
        except Exception as e:
            return f"Error communicating with AI model: {e}. Make sure your API key is correctly configured in .env."

if __name__ == "__main__":
    # Test script import check
    import pandas as pd
    print("Conversational RAG System Loaded.")
    chatbot = FitnessChatbot()
    # Test context retrieval
    ctx = chatbot._retrieve_relevant_context("How is my bench press looking?")
    print("Sample retrieved context:\n", ctx)
