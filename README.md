# SlotCraft API

Multi-business booking and scheduling REST API built with **Python 3.12**, **FastAPI**, and **PostgreSQL**.

## Stack

- **Framework:** FastAPI + Pydantic v2
- **Runtime:** Python 3.12 + Uvicorn
- **Testing & Quality:** Pytest, HTTPX, Ruff

## Quick Start (Local)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Copy environment variables
Copy-Item .env.example .env

# 4. Run development server
uvicorn app.main:app --reload
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`
