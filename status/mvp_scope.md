# MVP Scope & Requirements

The Minimum Viable Product (MVP) of `selfhunt` aims to provide an easy-to-use, offline-first health and workout logger with automated printable sheets, AI-assisted parsing, and Garmin sync features.

## Core Features of the MVP

### 1. Unified Logging (CSV & Excel)
- Local CSV tables as the source of truth:
  - `workouts.csv`: tracking weight, reps, sets, RIR (Reps in Reserve), RPE, barbell-weight inclusion status.
  - `cardio.csv`: tracking distance, duration, average heart rate, calories burned.
  - `daily_metrics.csv`: tracking sleep metrics, morning weight, steps, and Sunday body measurements (waist, chest, biceps, etc.).
- Auto-sync script to sync logs to structured Excel files containing active calculations (volume, estimated 1RM, weekly weight changes).

### 2. Switchable PDF Generation
- Generate printable, clean workout templates and weekly summary logs.
- Support for two generator methods:
  - **Method A (ReportLab)**: High-speed programmatic vector PDF builder.
  - **Method B (HTML-to-PDF)**: Complies HTML templates with custom CSS to print.
- Controlled via user configurations.

### 3. AI NLP Log Ingestion
- Accepts natural language inputs via chat/text box.
- Parses logs like "Heavy Leg Day: squat 100kg for 3 sets of 5 reps at RIR 2, dumbbell lunges 20kg 3x10 reps, morning weight was 81.2kg" into appropriate CSV tables.
- Swappable AI engines (Gemini, OpenAI, Claude, or local Ollama).

### 4. Optional Garmin Sync
- Authenticates securely with Garmin Connect using credentials defined in `.env`.
- Pulls daily steps, sleep quality breakdown, active minutes, and resting heart rate.
- Gracefully ignores failures/missing data if sync is disabled or offline.

### 5. Streamlit Dashboard
- Beautiful dark-mode user interface.
- Graphical timelines showing weight trends, strength gains, and weekly steps.
- Direct raw logs editor and interactive CSV view.
- PDF and Excel export buttons.
- Chat interface directly communicating with the RAG pipeline.

### 6. MCP Server Connection
- Implements the Model Context Protocol.
- Allows AI assistants to query workouts and bio-metrics directly.
