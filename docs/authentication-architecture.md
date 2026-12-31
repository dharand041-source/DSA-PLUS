# Authentication, Sessions, Staff TOTP, and RBAC Architecture

## 1. Overview
DSA VIRTUAL LAB implements self-hosted, server-side authentication using FastAPI, PostgreSQL 16, Redis 7, Argon2id (`argon2-cffi`), RFC 6238 TOTP (`pyotp`), Fernet authenticated encryption (`cryptography`), and local SVG QR generation (`qrcode`).

## 2. Cryptographic Key Separation
Three independent secrets are configured via environment variables (never hardcoded in production; startup fails closed if production placeholders are detected):
- `SESSION_HMAC_SECRET`: HMAC-SHA256 digests for `user_sessions`, `account_tokens`, `mfa_challenges`, and `staff_recovery_codes`.
- `CSRF_HMAC_SECRET`: HMAC-SHA256 digests for session-bound CSRF tokens (`X-CSRF-Token` / `dsa_csrf`).
- `MFA_ENCRYPTION_KEY`: 32-byte URL-safe base64 Fernet key for encrypting TOTP secrets at rest.

## 3. Authentication Flows
- **Student Login**: `POST /api/v1/auth/login` with `(institution_id, register_number, password)` -> Argon2id verification (with exact whitespace preservation and precomputed dummy hash for nonexistent accounts) -> issues `dsa_session` (HttpOnly) + `dsa_csrf` cookies.
- **Staff Login (Faculty, HOD, Admin)**: Password verification issues a 5-minute HttpOnly `dsa_mfa_challenge` cookie (`max_attempts=5`), never a full session. Staff must complete `/api/v1/auth/mfa/enroll` + `/mfa/enroll/confirm` (if not enrolled) or `/mfa/verify` / `/mfa/recovery` before receiving `dsa_session`.
- **Account Activation**: 24-hour single-use token (`account_tokens.purpose='activation'`), atomic consumption, password setup (12–128 chars, `<=512` UTF-8 bytes). Staff are routed to TOTP enrollment.
- **Password Recovery**: 30-minute single-use token (`account_tokens.purpose='password_recovery'`), generic `202` response, revokes all active sessions and MFA challenges on reset while preserving existing staff MFA enrollment.

## 4. Session Lifecycle & CSRF
- **Opaque Token**: 256-bit `secrets.token_urlsafe(32)` stored only as an HMAC-SHA256 digest.
- **Timeouts**: 30-minute sliding `idle_expires_at` (renewed when `< 20` minutes remain, capped at `expires_at`), 12-hour absolute `expires_at`.
- **Role Binding**: Every session binds to `user_roles.id` (`active_user_role_id`). Role switching rotates the session token, preserves `expires_at`, and requires MFA assurance for staff roles.
- **CSRF & Cookies**: `dsa_session` (`HttpOnly`, `SameSite=Lax`, `Secure` in production, host-only `Path=/`), `X-CSRF-Token` verified on all authenticated state-changing requests, plus `Origin` / `Referer` validation against `ALLOWED_ORIGINS`.

## 5. Role & Permission Matrix
| Role | Scope | Access |
| :--- | :--- | :--- |
| **Guest** | None (client-only) | Public DSA learning only (`/guest`); no DB account |
| **Student** | `institution_id` | Own records & enrolled sections (`AuthorizationPolicy.ensure_student_self`) |
| **Faculty** | `faculty_assignments` | Explicitly assigned sections & enrolled students (`ensure_faculty_section`, `ensure_faculty_student`) |
| **HOD** | `hod_assignments` | Assigned institution & department (`ensure_hod_department`) |
| **Admin** | `platform` | Platform-level administration; all sensitive operations audited |

## 6. Redis Rate Limiting
Atomic Lua `INCR` + `PEXPIRE` counters (failing closed with HTTP `503` when Redis is unavailable):
- `login`: 5 / 15m per `(institution, identifier)` hash; 20 / 15m per IP.
- `mfa/verify`, `mfa/enroll/confirm`, `mfa/recovery`: 5 / 5m per challenge; 15 / 15m per IP.
- `activate`, `password/forgot`, `password/reset`: 5 / 15m per IP and target.

## 7. Admin Bootstrap & Token Delivery
- **Admin Bootstrap**: Operator-only CLI `backend/scripts/bootstrap_admin.py --email ... --full-name ...` using `getpass.getpass()` and a PostgreSQL advisory lock (`pg_advisory_xact_lock`).
- **Token Delivery Limitation**: `UnconfiguredTokenDeliveryService` fails closed (`503 DELIVERY_UNAVAILABLE`) when no SMTP provider is configured; `InMemoryTokenDeliverySink` is used strictly in automated tests.

## 8. Database Migration (`0003_auth_mfa_sessions`)
- Extends `user_sessions` (`active_user_role_id`, `csrf_token_hash`, `idle_expires_at`, `last_seen_at`).
- Extends `staff_mfa_configs` (`pending_secret_encrypted`, `last_verified_step`).
- Adds `mfa_challenges` and `staff_recovery_codes`.
