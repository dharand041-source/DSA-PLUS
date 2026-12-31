# DSA VIRTUAL LAB — Technical Architecture

## 1. Overview

**DSA VIRTUAL LAB** is an independent educational platform built as a single-repository modular architecture with separate `frontend/` (Next.js App Router) and `backend/` (FastAPI modular monolith) applications.

## 2. Milestone 1 Foundation Decisions

### Backend (FastAPI Modular Monolith)
- **Framework**: FastAPI on Python 3.12 with Pydantic v2 and `pydantic-settings`.
- **API Versioning**: All endpoints are mounted under `/api/v1`.
- **Liveness vs. Readiness**:
  - `GET /api/v1/health` is a lightweight liveness probe returning HTTP `200` whenever the FastAPI process is running, without requiring PostgreSQL or Redis.
  - `GET /api/v1/ready` is a readiness probe that verifies bounded-timeout connectivity to both PostgreSQL (`SELECT 1`) and Redis (`PING`), returning HTTP `200` when ready or HTTP `503` when any required dependency is unavailable, without leaking credentials or stack traces.

### Frontend (Next.js App Router + TypeScript)
- **Same-Origin API Proxying**: `next.config.ts` rewrites `/api/v1/:path*` to the server-only `BACKEND_INTERNAL_URL` environment variable (`http://backend:8000` in Docker Compose or `http://127.0.0.1:8000` in native development).
- **Security Benefit**: Keeps browser API calls same-origin, avoiding cross-origin cookie/CSRF issues in subsequent authentication milestones and keeping internal backend URLs out of client bundles.

### Local Infrastructure (Docker Compose)
- **Services**: `frontend`, `backend`, `postgres` (`postgres:16-alpine`), and `redis` (`redis:7-alpine`).
- **Port Binding**: Only `frontend` (`127.0.0.1:3000`) and `backend` (`127.0.0.1:8000`) are bound to localhost; `postgres` and `redis` remain internal to the Compose network.
- **Container Isolation**:
  - `frontend` uses a dedicated named volume for `/app/node_modules` so host bind mounts do not shadow container dependencies.
  - `backend` installs its Python virtual environment at `/opt/venv` outside the `/app` bind mount.
  - `postgres` and `redis` persist data in named volumes (`pg_data`, `redis_data`).
