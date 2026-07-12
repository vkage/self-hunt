# Coding Practices & Guidelines

## 1. Directory Structure Rules
- **`/src`**: All executable source code (Streamlit UI, API backend, CLI scripts, PDF engines, Garmin connection engines, LLM connectors).
- **`/templates`**: Empty schemas and pre-designed CSV worklogs.
- **`/status`**: Tracking files, tasks, and progress reports in Markdown format.

## 2. Python Coding Style
- Write clean, PEP 8 compliant code.
- Always use type hints in function declarations.
- Document classes, helpers, and major functions with descriptive docstrings.
- Handle exceptions gracefully, logging failures instead of crashing, especially in external system sync jobs (like Garmin integration).

## 3. Configuration & Security Rules
- Sensitive variables (API keys, Garmin logins) MUST be placed inside a `.env` file.
- **NEVER commit the `.env` file or SQLite cache databases to the Git repository.**
- Add default mock configurations or comments to `.env.example` so setup is simple.
- Read general settings (units, active engines) from `settings.json`.

## 4. Git Workflows
- Keep commits focused and atomic.
- Commit messages should describe the changes clearly (e.g. `feat: add reportlab pdf generator engine`).
- Ensure code builds and tests pass before merging changes.
