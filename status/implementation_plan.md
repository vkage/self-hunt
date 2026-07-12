# Implementation Plan: selfhunt Health and Fitness Tracker

An advanced health, fitness, and biometric tracking platform (`selfhunt`) designed for long-term consistency, low-friction AI data logging, rich analytics, local offline-first templates, and extensible integrations (such as Garmin Connect and MCP servers).

---

## Production-Grade Architecture

The `selfhunt` application is built on a modern, robust, and extensible architecture designed to minimize user logging friction while maximizing insights through AI and integrations.

```mermaid
graph TD
    User([User]) -->|Voice / Text / OCR / UI| Streamlit[Streamlit Web App / Mobile View]
    Streamlit -->|Parse Raw Logs| AI_Gateway[AI Provider abstraction layer]
    AI_Gateway -->|OpenAI / Gemini / Claude / Local LLM| LLM[LLM API / Local Model Server]
    Streamlit -->|Save Local Logs| CSVs[(Worklog CSVs / Excels)]
    
    %% Integrations
    Garmin[Garmin Connect API] -.->|Optional Sync Daemon| Sync_Service[Integration Engine]
    Sync_Service -->|Sync to Logs| CSVs
    
    %% Storage & Search Cache
    Streamlit -->|Cache & Query Data| DB[(SQLite / PostgreSQL + pgvector)]
    LLM -->|Generate/Query Embeddings| DB
    
    %% Local Tools
    CSVs -->|Local Script| PDF_Gen[PDF Engine Router]
    PDF_Gen -->|Method A| ReportLab[ReportLab Engine]
    PDF_Gen -->|Method B| HtmlToPdf[HTML to PDF Engine]
    ReportLab -->|Printable PDF| User
    HtmlToPdf -->|Printable PDF| User
    
    %% MCP Connection
    AI_Client[MCP-Enabled AI Client] <-->|MCP Protocol| MCP_Server[selfhunt MCP Server]
    MCP_Server <--> CSVs
```

### Key Architectural Pillars:
1. **Low-Friction Logging Engine**: Integrates a voice-note transcriber and an LLM-based structured parser directly into a unified Streamlit app interface. Users can speak naturally or upload photos of training journals to have them parsed.
2. **Local-First Worklog Baseline**: Underneath the cloud architecture lies a highly robust local-first file-based log (`CSVs` and structured `Excel` sheets with built-in Excel formulas) ensuring zero vendor lock-in.
3. **Decoupled External Sync Engine (Garmin Connect)**: An asynchronous background worker syncs sleep metrics (duration, REM, deep, score), activity logs (GPS runs, heart-rate profiles), daily steps, and resting heart rate. **This is completely optional**—the app runs independently if Garmin is unavailable or credentials are missing. Sync interval (daily, weekly, manual) is fully configurable.
4. **Model Context Protocol (MCP) Server**: A native MCP server allows any LLM client (like Antigravity or standard IDE chat clients) to safely query, analyze, and chat directly with your fitness logs.
5. **pgvector Database Cache**: SQLite or PostgreSQL is used as a local cache database for quick text search, analytics aggregations, and semantic RAG vectors.
6. **Streamlit UI Interface**: Streamlit powers the visual portal, dashboard analytics, interactive log tables, and chatbot widget, providing an OS-agnostic interface running in any browser (desktop or mobile web view).

---

## Technology Stack

The stack scales from local scripts to a fully deployed cloud-ready system:

| Phase | Component | Technology Selected | Rationale |
| :--- | :--- | :--- | :--- |
| **Local Tools** | Data Storage | CSV / Excel (.xlsx) | Portable, eternal, spreadsheet-native, supports built-in formulas for local volume tracking. |
| **Local Tools** | PDF Engine | ReportLab AND HTML-to-PDF (Switchable) | Dynamic switching via settings between programmatic vector layout and HTML CSS compiling. |
| **Backend / DB** | App Cache & Search | SQLite / PostgreSQL + pgvector | Local data indexing, vector database for semantic chat. |
| **Integrations** | Garmin Sync | Python `garth` / Garmin Connect Client | Well-maintained wrapper to handle Garmin's OAuth/SSO login and retrieve raw JSON metrics. Sync status is isolated. |
| **AI Integration** | Processing & Chat | Generic AI Interface (Gemini, OpenAI, Anthropic, Local API) | Agnostic provider client. Allows easy integration with OpenAI, Gemini, Claude, or a self-hosted local model server. |
| **Frontend UI** | Dashboard & Logging | **Streamlit** (Python-based Web/Mobile) | OS-agnostic web app with built-in layout widgets, rich charting capabilities, and fast development turnaround using standard Python. |

---

## Global Application Configuration (`settings.json`)

To customize behaviors, units, and logging rules, a central `settings.json` is created locally:

```json
{
  "units": {
    "weight": "kg", 
    "distance": "km",
    "measurements": "cm"
  },
  "intensity": {
    "metric": "RIR", 
    "allow_switch": true
  },
  "pdf": {
    "engine": "reportlab" 
  },
  "ai": {
    "provider": "openai_compatible", 
    "model": "local-model",
    "base_url": "http://localhost:1234/v1"
  },
  "garmin": {
    "sync_enabled": false,
    "sync_frequency": "manual" 
  }
}
```

---

## Proposed Worklog Schemas (CSV / Excel)

We will maintain three primary sheets to represent all aspects of fitness, cardio, and health:

### 1. Workouts Log (`workouts.csv`)
Logs resistance training sessions set-by-set.
- `date` (YYYY-MM-DD)
- `time` (HH:MM)
- `exercise_name` (e.g., *Bench Press*, *Dumbbell Bicep Curl*)
- `equipment_type` (`barbell`, `dumbbell`, `kettlebell`, `bodyweight`, `cable`, `machine`)
- `weight` (float - actual weight lifted)
- `barbell_weight_included` (boolean - `true` for barbells where bar weight is included in total, e.g. 20kg bar + 40kg plates = 60kg logged)
- `set_number` (int - set counter)
- `reps` (int)
- `rir` (float - Reps in Reserve, 0-5+ scale)
- `rpe` (float - Rate of Perceived Exertion, calculated as `10 - rir` or logged directly)
- `calculated_volume` (float - Excel formula: `weight * reps`)
- `estimated_1rm` (float - Excel formula using Epley's equation: `weight * (1 + reps/30)`)
- `notes` (text)

### 2. Cardio Log (`cardio.csv`)
Logs cardiovascular workouts.
- `date` (YYYY-MM-DD)
- `activity_type` (e.g., *Running*, *Cycling*, *Swimming*, *Rowing*)
- `duration_minutes` (float)
- `distance_km` (float)
- `avg_heart_rate` (int)
- `calories_burned` (float)
- `notes` (text)

### 3. Daily Metrics & Sunday Measurements (`daily_metrics.csv`)
Logs daily biological markers, with body dimensions recorded specifically on Sundays.
- `date` (YYYY-MM-DD)
- `morning_weight_kg` (float)
- `steps` (int)
- `sleep_hours` (float)
- `sleep_score` (int, 1-100)
- `resting_heart_rate` (int)
- **Sunday Body Measurements** (populated on Sundays):
  - `neck_cm` (float)
  - `chest_cm` (float)
  - `waist_cm` (float)
  - `hips_cm` (float)
  - `bicep_l_cm` (float)
  - `bicep_r_cm` (float)
  - `thigh_l_cm` (float)
  - `thigh_r_cm` (float)
  - `calf_l_cm` (float)
  - `calf_r_cm` (float)
- `notes` (text)

---

## 10-Step Build Plan for `selfhunt`

The project will be built iteratively, transitioning from simple local trackers to an advanced AI-powered health portal.

### Detailed Steps:

1. **Step 1: Setup, Status & Git Initialization**
   - Initialize local git repository.
   - Prompt the user to input remote GitHub repository URL and configure branch synchronization.
   - Establish workspace layout: `/src` for code, `/templates` for worklogs, `/status` for tracking markdowns.
   - Create status files: `progress.md`, `todo.md`, `mvp_scope.md`, `coding_practices.md`.
   - Setup `.gitignore` to strictly exclude `.env`, `*credentials*`, local DB storage, and raw login cache files.

2. **Step 2: Config, CSV/Excel Schema & Local CLI Tracker**
   - Write `settings.json` file supporting switchable units, intensity models (RIR vs RPE), and PDF compilation preferences.
   - Create standard CSV template files (`workouts.csv`, `cardio.csv`, `daily_metrics.csv`).
   - Develop Python tracking script (`src/tracker.py`) to easily log activities from the command-line.
   - Add Excel migration script (`src/to_excel.py`) that outputs `.xlsx` worksheets with live formulas (`calculated_volume`, `estimated_1rm`, weekly average weight delta, steps sums).

3. **Step 3: Switchable PDF Generator**
   - Implement `src/pdf_generator.py` routing layer.
   - Develop **Method A (ReportLab)**: Programmatic vector layout, lightweight, precise printable grids.
   - Develop **Method B (HTML-to-PDF)**: Complies HTML/CSS layout (using Weasyprint or Playwright) for rich styling.
   - Add toggle in `settings.json` to swap methods. Embed basic Matplotlib analytics charts into the resulting page.

4. **Step 4: Generic AI Gateway & Logger Engine**
   - Design a provider-agnostic AI wrapper (`src/ai_client.py`) supporting Google Gemini API, OpenAI, Anthropic, or any local self-hosted API (Ollama/LM Studio) via configurable endpoints.
   - Create a natural language parser to structure voice transcriptions / typed logs into CSV items.
   - Add multi-modal OCR processor for notebook scans.

5. **Step 5: FastAPI Backend & Local database cache**
   - Define SQL schemas matching the CSV/Excel structures.
   - Build a lightweight FastAPI application (`src/app/`) exposing API endpoints.
   - Cache CSV values in a local SQLite/PostgreSQL instance to power fast search queries and analytics.

6. **Step 6: selfhunt MCP Server**
   - Implement an MCP server (`src/mcp/`) that exposes tools: `log_workout`, `log_metrics`, `get_workout_history`, `get_biometric_summary`.
   - Connect MCP server to the FastAPI endpoints or local CSV files directly, enabling direct LLM interrogation of health metrics.

7. **Step 7: Garmin Connect Optional Daemon**
   - Build a background worker (`src/sync_garmin.py`) using `garth` wrapper.
   - Enable user credential storage in `.env` (non-git).
   - Sync steps, sleep scores, RHR, and activities. Ensure complete failure-resilience: if Garmin sync fails or is disabled in `settings.json`, the app falls back to manual entry gracefully.

8. **Step 8: Analytics & Progression Engine**
   - Build metrics calculation library (`src/analytics/`) utilizing Pandas.
   - Compute running weekly averages, 1RM estimations, correlation calculations (e.g. sleep duration vs. workout RIR).

9. **Step 9: Chat-with-your-Data RAG System**
   - Set up vector search index using PGVector (or lightweight ChromaDB for local deployments).
   - Compute embeddings for old workouts/cardio entries.
   - Build a query pipeline letting users chat naturally with their historical records.

10. **Step 10: Final UI (Streamlit Web Dashboard)**
    - Implement a polished Streamlit web application.
    - Features: Dark-mode dashboard, interactive charts (Altair/Plotly/Streamlit-native), logging forms, voice-note uploads, and a conversational chat-with-your-data window.

---

## Verification Plan

### Automated Tests
- Command to run backend tests: `pytest`
- Command to lint styles and config: `flake8` and `npm run lint`

### Manual Verification
- Verify terminal logs input to CSV correctly.
- Open generated `.xlsx` and verify equations evaluate correctly.
- Compile both ReportLab and HTML-based PDF and compare layouts.
- Test LLM parsing inputs by feeding raw voice/text lines.
