# DSA VIRTUAL LAB — Database Architecture

## 1. Overview

**DSA VIRTUAL LAB** uses **PostgreSQL 16** as the primary source of truth with **SQLAlchemy 2.x** models, **Alembic** versioned migrations, `psycopg` v3, UUIDv4 primary keys, and UTC-aware `TIMESTAMPTZ` timestamps.

---

## 2. Implemented Core Schema ER Diagram (Milestone 3)

```mermaid
erDiagram
    institutions ||--o{ departments : "has"
    institutions ||--o{ academic_years : "defines"
    departments ||--o{ years_of_study : "offers"
    academic_years ||--o{ years_of_study : "scopes"
    years_of_study ||--o{ semesters : "contains"
    semesters ||--o{ sections : "divides into"

    institutions ||--o{ users : "contains"
    departments ||--o{ users : "primary dept"
    users ||--o{ user_roles : "assigned"
    roles ||--o{ user_roles : "grants"
    users ||--o| student_profiles : "has"
    users ||--o| staff_profiles : "has"
    users ||--o| staff_mfa_configs : "configures"
    users ||--o{ user_sessions : "opens"
    users ||--o{ account_tokens : "receives"
    users ||--o{ user_status_history : "logs"

    departments ||--o{ membership_codes : "issues"
    users ||--o{ membership_codes : "holds"
    membership_codes ||--o{ membership_code_history : "records"

    users ||--o{ student_enrollments : "enrolls"
    sections ||--o{ student_enrollments : "contains"
    users ||--o{ faculty_assignments : "teaches"
    sections ||--o{ faculty_assignments : "assigned"
    users ||--o{ hod_assignments : "leads"
    departments ||--o{ hod_assignments : "managed by"

    users ||--o{ audit_logs : "actor"
```

---

## 3. Conceptual Future Feature Domains (M6–M14, Deferred Migrations)

```mermaid
flowchart LR
    Core["Core Schema (M3): Institutions, Departments, Sections, Users, Roles"]
    M6["M6 Learning: Categories, Concepts, Prerequisites, Examples, Quizzes, Progress"]
    M7["M7 Visualizations: VisualizationConfigs"]
    M8["M8 Compiler: LanguageConfigs, CodingProblems, CodeSubmissions, ExecutionJobs, TestCaseResults"]
    M9["M9 Lab Experiments: LabManuals, Experiments (17 C activities), Versions, Assignments, TestCases, Submissions"]
    M10["M10 Viva: VivaRubrics, VivaQuestions, QuestionVersions, VivaAttempts, VivaResponses"]
    M11["M11 Marks & Practical: AssessmentRules (75 marks), Components, CalculatedMarks, MarkCorrections, PracticalAttempts"]
    M12["M12 XP & Leaderboard: XpRules, XpTransactions, LevelDefinitions, Achievements, UserAchievements"]
    M14["M14 Admin & Reports: Announcements, Notifications, CsvImportJobs, ReportExports"]

    Core --> M6 --> M7
    Core --> M8 --> M9 --> M10 --> M11 --> M12
    Core --> M14
```

---

## 4. Table-by-Table Data Dictionary (21 Implemented Tables)

### Academic Hierarchy (`backend/app/models/academic.py`)
1. **`institutions`**: `id` (UUID PK), `code` (unique), `name`, `is_active`, `created_at`, `updated_at`.
2. **`departments`**: `id` (UUID PK), `institution_id` (FK), `code` (`^[A-Z0-9]{2,10}$`), `name`, `is_active`; unique `(id, institution_id)`, `(institution_id, code)`.
3. **`academic_years`**: `id` (UUID PK), `institution_id` (FK), `label`, `start_date`, `end_date` (`end_date > start_date`), `is_current`; unique `(id, institution_id)`, `(institution_id, label)`.
4. **`years_of_study`**: `id` (UUID PK), `institution_id`, `department_id`, `academic_year_id`, `year_number` (`1..6`); composite FKs to `departments` and `academic_years`; unique `(department_id, academic_year_id, year_number)`.
5. **`semesters`**: `id` (UUID PK), `institution_id`, `department_id`, `academic_year_id`, `year_of_study_id`, `year_number`, `semester_number` (`1..12`, `semester_number IN (year_number * 2 - 1, year_number * 2)`); composite FK to `years_of_study`; unique `(year_of_study_id, semester_number)`.
6. **`sections`**: `id` (UUID PK), `institution_id`, `department_id`, `academic_year_id`, `semester_id`, `name`, `is_active`; composite FK to `semesters`; unique `(semester_id, name)`.
7. **`student_enrollments`**: `id` (UUID PK), `institution_id`, `department_id`, `academic_year_id`, `semester_id`, `section_id`, `student_user_id`, `status` (`active|completed|transferred|withdrawn`), `enrolled_at`, `completed_at`; composite FKs to `sections` & `users`; partial unique index `uq_student_active_enrollment_per_semester` (`WHERE status = 'active'`).
8. **`faculty_assignments`**: `id` (UUID PK), `institution_id`, `department_id`, `academic_year_id`, `section_id`, `faculty_user_id`, `is_active`; composite FKs to `sections` & `users`; unique `(faculty_user_id, section_id)`.
9. **`hod_assignments`**: `id` (UUID PK), `institution_id`, `department_id`, `hod_user_id`, `is_active`, `assigned_at`, `ended_at`; composite FKs to `departments` & `users`; partial unique index `uq_active_hod_per_department` (`WHERE is_active = true`).

### Users, Roles & Membership (`backend/app/models/users.py`)
10. **`roles`**: `id` (UUID PK), `name` (`student|faculty|hod|admin`), `scope_type` (`platform|institution|department|section`), `description`.
11. **`users`**: `id` (UUID PK, immutable), `institution_id` (nullable for platform Admin), `primary_department_id` (nullable), `email` (unique), `full_name`, `password_hash` (Argon2id placeholder, nullable pre-activation), `status` (`pending_activation|active|suspended|archived`).
12. **`user_roles`**: `id` (UUID PK), `user_id`, `role_id`, `role_scope_type`, `scope_level`, `institution_id`, `department_id`; composite FK `(role_id, role_scope_type)` + check constraints preventing non-admin roles from receiving `platform` scope; `UniqueConstraint(..., postgresql_nulls_not_distinct=True)`.
13. **`student_profiles`**: `id` (UUID PK), `user_id` (unique), `institution_id`, `register_number`; unique `(institution_id, register_number)`.
14. **`staff_profiles`**: `id` (UUID PK), `user_id` (unique), `institution_id`, `staff_code`; unique `(institution_id, staff_code)`.
15. **`membership_codes`**: `id` (UUID PK), `institution_id`, `department_id`, `code` (`^DSA-[A-Z0-9]{2,10}-[A-Z0-9]{6}$`, unique), `status` (`active|suspended|archived`), `current_user_id`; partial unique index `uq_membership_active_holder`.
16. **`membership_code_history`**: `id` (UUID PK), `membership_code_id`, `institution_id`, `department_id`, `user_id`, `action` (`assigned|suspended|archived|reassigned`), `actor_user_id`, `reason`, `occurred_at`.
17. **`user_status_history`**: `id` (UUID PK), `user_id`, `previous_status`, `new_status`, `actor_user_id`, `reason`, `occurred_at`.

### Authentication Storage & Audit (`backend/app/models/auth.py`, `audit.py`)
18. **`user_sessions`**: `id` (UUID PK), `user_id`, `session_token_hash` (unique SHA-256/HMAC digest), `expires_at` (`> created_at`), `revoked_at`, `ip_address`, `user_agent`.
19. **`account_tokens`**: `id` (UUID PK), `user_id`, `purpose` (`activation|password_recovery`), `token_hash` (unique digest), `expires_at` (`> created_at`), `consumed_at`, `revoked_at`.
20. **`staff_mfa_configs`**: `id` (UUID PK), `user_id` (unique), `totp_secret_encrypted` (encrypted via external app key, never stored raw), `is_enabled`, `enrolled_at`, `last_verified_at`.
21. **`audit_logs`**: `id` (UUID PK), `institution_id` (nullable), `actor_user_id` (nullable), `action`, `resource_type`, `resource_id`, `metadata_json` (`JSONB`, sanitized), `occurred_at`.

---

## 5. Strategy Summaries

- **Academic Progression**: Completing a term marks the `student_enrollments` row `completed` (`completed_at` set) and inserts a new `active` row for the next `academic_year_id` + `section_id`, preserving all historical records.
- **Tenant Isolation & RLS Evaluation**: Composite foreign keys (`(department_id, institution_id)`) reject cross-institution links in PostgreSQL, and `ScopedRepository` requires explicit `institution_id`. PostgreSQL Row-Level Security (RLS) is deferred to Milestone 15 (Security Hardening) because it requires per-transaction `SET LOCAL` session variables and explicit bypasses for Alembic migrations and platform Admin queries; database constraints complement—but do not replace—backend RBAC.
- **Membership Code Lifecycle**: Suspended codes retain `current_user_id` (reserved). Archiving sets `status = 'archived'` and `current_user_id = NULL`. Reassignment within the same `(institution_id, department_id)` updates `current_user_id` and appends to `membership_code_history` without transferring historical marks or submissions.
- **MFA Encryption Strategy**: Staff TOTP secrets are encrypted/decrypted in the application layer using an environment-injected symmetric key (`TOTP_ENCRYPTION_KEY`, never committed to Git or stored in PostgreSQL) before writing `totp_secret_encrypted`.
- **Migrations, Backup & Recovery**:
  - Forward migration: `alembic upgrade head`.
  - Drift check: `alembic check`.
  - Destructive downgrade/upgrade verification runs **only** on disposable `dsa_virtual_lab_test`.
  - Backups use logical `pg_dump -Fc` snapshots of `dsa_virtual_lab` stored outside Git; `pg_data` Docker volume persists local dev state.
- **Known Unresolved Requirements**: Experiment 5.b manual clarification (M9), Viva 5-category rubric (M10), XP/level thresholds (M12), and SWE180 coverage verification (M6) remain deferred to their respective milestones.
