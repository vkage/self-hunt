# 🏹 selfhunt | Health & Fitness Tracker

A production-grade, offline-first health, biometric, and fitness tracking platform designed for long-term consistency, low-friction AI data entry, rich analytics, and extensible integrations.

## 🚀 Key Features

1. **Offline-First & Local-First**: Your workouts, cardio, and biometric metrics are logged locally in highly structured CSV templates.
2. **Styled Excel Migrator**: Built-in script converts CSV tables to a beautifully formatted `.xlsx` workbook containing active formulas (automatically tracking volume and estimating 1RM).
3. **Switchable PDF Generator**: Programmatic **ReportLab** or compiled **HTML-to-PDF** layout engine that generates styled, printable weekly workout logs, biometrics, and progress charts.
4. **AI Log Ingestion (Gemini / OpenAI / Claude / Local)**: Natural language parser that takes unstructured notes ("Squatted 100kg for 3 sets of 5 reps at RPE 9. Morning weight was 78.5kg") and logs them into structured records. Supportsvision/OCR scan uploads of training notebook sheets.
5. **FastAPI Backend Gateway**: Fast CRUD endpoints caching local CSV logs into a SQLite database.
6. **Model Context Protocol (MCP) Server**: Exposes stdio tools to let your IDE's AI assistant inspect logs, record metrics, and build PDFs.
7. **Optional Garmin Connect Sync**: Optional background syncing of sleep hours, sleep scores, daily steps, and resting heart rate. Resilient to failures when offline.
8. **Streamlit Web Portal**: Dark-mode glassmorphic user dashboard featuring data visualization, interactive logging forms, voice-note log inputs, and a fitness chatbot linking to the RAG database.

---

## 📂 Project Structure

```text
selfhunt/
├── .venv/                      # Python virtual environment
├── config/
│   └── ai_config.json          # Structured AI profiles (Gemini/OpenAI/Claude)
├── src/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── database.py         # SQLAlchemy SQLModel cache database
│   │   ├── main.py             # FastAPI backend server
│   │   └── models.py           # SQL data schemas
│   ├── ai_client.py            # Generic AI gateway (OpenAI/Gemini/Local LLMs)
│   ├── analytics.py            # Pandas analytical calculations library
│   ├── app_ui.py               # Streamlit web dashboard portal
│   ├── mcp_server.py           # Model Context Protocol stdio server
│   ├── pdf_generator.py        # Switchable printable PDF compiler
│   ├── sync_garmin.py          # Garmin Connect synchronization daemon
│   └── tracker.py              # Interactive local CLI tracker script
├── templates/                  # Source of truth local CSV logs
│   ├── workouts.csv
│   ├── cardio.csv
│   └── daily_metrics.csv
├── .env.example                # Example environment keys template
├── .gitignore                  # Git commit exclusions list
├── README.md                   # Setup guide
├── requirements.txt            # Package dependencies list
└── settings.json               # Central application settings (units, engines)
```

---

## 🛠️ Installation & Setup

### 1. Recreate the Virtual Environment (Python 3.12 Recommended)
```bash
# Clone the repository and navigate in
git clone https://github.com/vkage/self-hunt.git
cd self-hunt

# Create the virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure Environment Secrets
1. Rename `.env.example` to `.env`.
2. Add your LLM keys (Gemini, OpenAI, or Anthropic) or set local model URLs.
3. Configure your Garmin credentials (optional).

### 3. Customize Preferences (`settings.json`)
Configure your units (kg/lb, cm/in), intensity modes (RIR or RPE), and default PDF engine (`reportlab` or `html`).

---

## 🖥️ Running the Application

### 1. Web Portal & Dashboard (Streamlit)
Launch the beautiful user interface in your browser:
```bash
streamlit run src/app_ui.py
```

### 2. Interactive CLI Tracker
For fast logging without launching a web browser:
```bash
python src/tracker.py
```

### 3. FastAPI Server Gateway
For API access and developer routes:
```bash
uvicorn src.app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. Garmin Connect Sync
Trigger manually or configure as a cron task:
```bash
python src/sync_garmin.py
```

### 5. Compile PDF/Excel Sheets
```bash
# Compile printable journal
python src/pdf_generator.py

# Compile Excel logbook
python src/to_excel.py
```

### 6. Register with Claude Desktop / Cursor (MCP)
Add the following block to your MCP config json file:
```json
"selfhunt": {
  "command": "wsl",
  "args": [
    "/home/vivekkvasishtha/repos/AntiGravity/selfhunt/.venv/bin/python3",
    "/home/vivekkvasishtha/repos/AntiGravity/selfhunt/src/mcp_server.py"
  ]
}
```
