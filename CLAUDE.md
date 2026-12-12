# CLAUDE.md — Daily Brew Tech Suite Engineering Guide

## Architecture
Modular Flask application following a clean layered pattern:
- `routes/` — HTTP & JSON REST blueprints (`store_routes.py`, `chat_routes.py`, `order_routes.py`)
- `services/` — Business logic (`store_service.py`, `ai_service.py`, `fallback_service.py`, `retrieval_service.py`, `cache_service.py`, `order_service.py`, `evaluation_service.py`)
- `database/` — SQLite connection/schema (`database.py`), dataclasses (`models.py`), idempotent synthetic seeder (`seed.py`)
- `data/` — JSON catalogs (`products.json`, `offers.json`, `knowledge_base.json`, `evaluation_questions.json`)
- `templates/` & `static/` — Jinja2 templates, CSS 3D design system, and Vanilla JS

## Technologies
- Python 3.12, Flask 3.1.3, SQLite (WAL mode), `requests`, `python-dotenv`, `pytest`

## Setup & Development Commands (Windows PowerShell)
```powershell
.\setup.bat
.\run.bat
```
Or manually:
```powershell
.\venv\Scripts\python.exe app.py
.\venv\Scripts\python.exe -m pytest -v
```

## Database Information
- SQLite database at `database/daily_brew.db` (configurable via `DATABASE_URL`).
- Tables: `orders`, `support_tickets`, `response_cache`.
- `seed_database()` only inserts synthetic records (`is_synthetic = 1`) when `orders` is empty.

## API Configuration
- Configure `.env` using `.env.example` (`LLM_API_KEY`, `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_BASE_URL`, `LLM_TIMEOUT_SECONDS`).
- Never hardcode API keys or expose them to frontend templates/JS.
- Order-specific queries (`DB-xxxxx`, `AWB-xxxxxx`) are handled locally via SQLite and never sent to external LLM APIs.

## Coding Conventions & Rules
- Use parameterized SQLite queries (`?`) everywhere.
- Calculate all cart totals and discounts server-side.
- Keep animations GPU-friendly (`transform`, `opacity`) and respect `prefers-reduced-motion` + `.reduced-motion`.
- Never fabricate test results, token usage, or order statuses.
