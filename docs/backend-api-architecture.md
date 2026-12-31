# DSA VIRTUAL LAB — Backend API Architecture

## 1. API Routing & Versioning
- All API routes are mounted under `/api/v1` via [router.py](file:///d:/Projects/DSA-PLUS-DEV/backend/app/api/v1/router.py).
- **Implemented Public Endpoints**:
  - `GET /api/v1/health` — liveness probe (`200`).
  - `GET /api/v1/ready` — bounded-timeout PostgreSQL & Redis readiness (`200` / `503`).
- **Deferred Protected Endpoints (Milestone 5+)**:
  - Authentication (`/api/v1/auth/*`) and domain CRUD routes (academic hierarchy, users, membership codes, enrollments, assignments, audit logs) remain unregistered and protected by the fail-closed `401` dependency in [auth_boundary.py](file:///d:/Projects/DSA-PLUS-DEV/backend/app/core/auth_boundary.py) until Milestone 5 implements real Argon2id + session + TOTP + RBAC verification.

## 2. Request & Response Lifecycle
1. `RequestContextMiddleware` ([middleware.py](file:///d:/Projects/DSA-PLUS-DEV/backend/app/core/middleware.py)) validates incoming `X-Request-ID` (`^[A-Za-z0-9_-]{8,64}$`) or generates a UUID4 hex ID, measures request duration, attaches security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`), and emits a redacted JSON log entry using the matched route template.
2. OpenAPI (`/docs`, `/redoc`, `/openapi.json`) is enabled in `development`/`test` and disabled by default when `app_env == "production"`.

## 3. Error Response Contract & Exception Handling
Centralized handlers in [exceptions.py](file:///d:/Projects/DSA-PLUS-DEV/backend/app/core/exceptions.py) return:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "request_id": "...",
    "details": [{"loc": ["body", "field"], "msg": "...", "type": "..."}]
  }
}
```
- Pydantic validation errors are sanitized (rejected input values and raw `ctx` are stripped).
- Recognized PostgreSQL `IntegrityError` SQLSTATEs map to `409` (`23505`) or `400` (`23503`, `23514`); unexpected DB/internal errors return generic `500` `INTERNAL_SERVER_ERROR` without SQL or stack traces.

## 4. Pagination, Filtering & Sorting
- `PaginationParams` ([pagination.py](file:///d:/Projects/DSA-PLUS-DEV/backend/app/core/pagination.py)): `page >= 1` (default `1`), `page_size` `1..100` (default `20`).
- `apply_sorting` validates `sort_by` against an explicit column allowlist and appends a unique tie-breaker column (`id`) for deterministic paging. Result and count queries share identical tenant filters.

## 5. Transaction Management, Repositories & Services
- **Unit of Work** ([uow.py](file:///d:/Projects/DSA-PLUS-DEV/backend/app/db/uow.py)): One explicit `UnitOfWork(db)` transaction boundary per complete business operation. Repositories only `flush()`, never `commit()`.
- **Savepoints**: `begin_nested()` is used exclusively for bounded collision recovery (e.g., `MembershipCodeService.allocate_code` retrying `uq_membership_codes_code` collisions) and never commits the outer transaction.
- **Tenant Isolation**: `ScopedRepository` requires explicit `institution_id` (and `department_id` where scoped) on all reads, direct UUID lookups, writes, counts, and pagination; `PlatformRepository` is isolated for Admin-only platform queries.
- **Audit Logging**: `AuditService` recursively redacts sensitive keys via `sanitize_log_payload` and writes `AuditLog` within the same transaction. `AuditRepository` exposes append-only `create_event` and `list_events` (application-level append-only in Milestone 4; DB-level `REVOKE UPDATE, DELETE` / triggers planned in Milestone 15 security hardening).
