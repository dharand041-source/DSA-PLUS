# DSA VIRTUAL LAB

An independent, zero-cost educational web platform for learning Data Structures and Algorithms (DSA), built with Next.js App Router, FastAPI, PostgreSQL, and Redis.

> **Disclaimer**: DSA VIRTUAL LAB is an independent personal educational project and is not an officially authorized college examination system or college-owned platform.

## Architecture Overview

- **Frontend (`frontend/`)**: Next.js App Router, React, TypeScript, Tailwind CSS, Vitest. Proxies `/api/v1/*` requests same-origin to the FastAPI backend via `BACKEND_INTERNAL_URL`. Includes Student & Guest DSA Learning Roadmaps (`/student/concepts`, `/guest/concepts`), Dynamic Concept Detail Pages (`/student/concepts/[slug]`, `/guest/concepts/[slug]`), and Quiz Pages (`/student/concepts/[slug]/quiz`, `/guest/concepts/[slug]/quiz`).
- **Backend (`backend/`)**: Python 3.12, FastAPI modular monolith under `/api/v1`, Pydantic Settings, SQLAlchemy + `psycopg`, Redis client, Pytest, Ruff. Includes the DSA curriculum sync CLI (`python -m scripts.sync_curriculum [--dry-run]`, 12 modules / 50 authored concepts) and `/api/v1/learning/*` APIs.
- **Infrastructure (`docker-compose.yml`)**: Local-first container stack with `frontend`, `backend`, `postgres` (`postgres:16-alpine`), and `redis` (`redis:7-alpine`).
- Additional technical decisions are documented in [docs/architecture.md](docs/architecture.md).

## Prerequisites

- **Git** (`2.55+`)
- **Node.js** (`24.x`) and **npm** (`11.x`)
- **Python** (`3.12.x`)
- **Docker Desktop** with **WSL2 Ubuntu** and **Docker Compose** (`v5.x` / `v2+`)

## Environment Setup

1. Copy `.env.example` to `.env` at the repository root:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Update any local development values in `.env` as needed. Never commit `.env` or real credentials.
3. Note:
   - For **Docker Compose**, `DATABASE_URL` uses host `postgres`, `REDIS_URL` uses host `redis`, and `BACKEND_INTERNAL_URL` uses `http://backend:8000`.
   - For **native local development**, use `127.0.0.1` for PostgreSQL/Redis (if running locally) and `BACKEND_INTERNAL_URL=http://127.0.0.1:8000`.

## Installation

### Backend (Native)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### Frontend (Native)
```powershell
cd frontend
npm ci
```

## Running the Application

### Docker Compose (Recommended)
```powershell
docker compose up --build -d
docker compose ps
```
- Frontend: `http://127.0.0.1:3000`
- Backend Health: `http://127.0.0.1:8000/api/v1/health`
- Backend Readiness: `http://127.0.0.1:8000/api/v1/ready`
- Proxied Health via Frontend: `http://127.0.0.1:3000/api/v1/health`

To stop containers (preserving volumes):
```powershell
docker compose down
```

### Native Development
**Backend**:
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
**Frontend**:
```powershell
cd frontend
$env:BACKEND_INTERNAL_URL="http://127.0.0.1:8000"
npm run dev
```

## Testing & Verification Commands

### Backend
```powershell
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe -v
```

### Frontend
```powershell
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

## Database Migrations & Synthetic Seed

Run Alembic migrations and the idempotent synthetic development seed inside the `backend` container:
```powershell
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend python -m scripts.seed
```

## Current Milestone Status

- **Milestone 5 — Authentication, Sessions, Staff TOTP & RBAC**: Completed on branch `feature/authentication`. See [docs/authentication-architecture.md](docs/authentication-architecture.md), [docs/backend-api-architecture.md](docs/backend-api-architecture.md), and [docs/database-architecture.md](docs/database-architecture.md).
- **Milestone 6, Phases 6.1–6.9 — DSA Learning System, Progress & Sequential Unlocking**: Implemented on branch `feature/dsa-learning` (12 modules, 50 authored concepts, 85 prerequisite edges, 500 student + 500 guest MCQs, server-side quiz engine, student PostgreSQL progress + reconciliation, guest IndexedDB progress, and full 50-concept sequential unlocking). See [docs/dsa-learning-architecture.md](docs/dsa-learning-architecture.md).
  - Quiz & progress verification commands:
    - `docker compose exec -T backend python -m scripts.validate_content --strict-release`
    - `docker compose exec -T backend python -m scripts.validate_quizzes --bank both`
    - `docker compose exec -T backend python -m scripts.sync_quizzes --dry-run`
    - `docker compose exec -T backend python -m scripts.reconcile_progress --dry-run`

## Troubleshooting

- **Windows Docker/WSL2 Sandbox Errors**: If running inside a restricted sandbox, Docker and WSL2 commands must be executed outside the sandbox with explicit approval.
- **Stale `node_modules` in Docker**: `docker-compose.yml` isolates `/app/node_modules` in a named volume (`frontend_node_modules`). If `package.json` changes, rebuild with `docker compose build frontend`.
- **Readiness Endpoint Returns `503`**: Verify `postgres` and `redis` containers are healthy (`docker compose ps`) and `DATABASE_URL` / `REDIS_URL` match your active environment.
