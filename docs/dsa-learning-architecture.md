# DSA Learning System Architecture (Milestone 6 — Phase 6.1 Specification)

> **Status**: Phase 6.1 Architecture Specification (Planning Only — no production code or migrations applied).
> **Branch**: `feature/dsa-learning` | **Base**: `c13b2b2`

---

## 1. SWE180 Reference Coverage & Licensing Findings

- **Reference URL**: `https://swe180.com/`
- **Coverage Findings** (inspected via web search):
  - SWE180 organizes DSA into ~20 structured modules and a 148+ problem DSA Beginner Sheet covering I/O, arrays, matrices, strings, searching, sorting, recursion, bit manipulation, linked lists, stacks, queues, hashing, trees (BST, AVL), heaps, tries, graphs (BFS, DFS, shortest path), greedy, backtracking, and dynamic programming, paired with interactive visualizers and a multi-language IDE.
- **Licensing & IP Policy**:
  - SWE180's Terms of Service reserve all visualizers, curated sheets, code, text, and branding as exclusive property of SWE180 and prohibit copying, scraping, or redistributing content without written permission.
  - **Compliance**: DSA VIRTUAL LAB uses SWE180 strictly as a high-level topic and visualization coverage reference. All educational explanations, pseudocode, dry runs, C/C++/Java/Python examples, and 500+ quiz questions are authored 100% independently.

---

## 2. Final 12-Module, 50-Concept Curriculum & Prerequisite DAG

| # | Slug | Title | Module | Prerequisites |
| :- | :--- | :--- | :--- | :--- |
| 1 | `intro-data-structures` | Introduction to Data Structures | M1: Foundations | `[]` |
| 2 | `intro-algorithms` | Introduction to Algorithms | M1: Foundations | `intro-data-structures` |
| 3 | `time-complexity` | Time Complexity | M1: Foundations | `intro-algorithms` |
| 4 | `space-complexity` | Space Complexity | M1: Foundations | `intro-algorithms` |
| 5 | `asymptotic-notation` | Asymptotic Notation | M1: Foundations | `time-complexity`, `space-complexity` |
| 6 | `array-fundamentals` | Array Fundamentals | M2: Arrays & Strings | `asymptotic-notation` |
| 7 | `array-traversal` | Array Traversal | M2: Arrays & Strings | `array-fundamentals` |
| 8 | `array-insertion-deletion` | Array Insertion & Deletion | M2: Arrays & Strings | `array-traversal` |
| 9 | `multidimensional-arrays` | Multidimensional Arrays | M2: Arrays & Strings | `array-traversal` |
| 10 | `string-operations` | String Operations | M2: Arrays & Strings | `array-traversal` |
| 11 | `linear-search` | Linear Search | M3: Searching | `array-traversal` |
| 12 | `binary-search` | Binary Search | M3: Searching | `linear-search` |
| 13 | `bubble-sort` | Bubble Sort | M4: Sorting | `array-traversal`, `asymptotic-notation` |
| 14 | `selection-sort` | Selection Sort | M4: Sorting | `array-traversal`, `asymptotic-notation` |
| 15 | `insertion-sort` | Insertion Sort | M4: Sorting | `array-traversal`, `asymptotic-notation` |
| 16 | `counting-sort` | Counting Sort | M4: Sorting | `array-traversal`, `asymptotic-notation` |
| 17 | `recursion-base-cases` | Recursion Base Cases | M5: Recursion | `intro-algorithms`, `space-complexity` |
| 18 | `recursive-calls` | Recursive Calls | M5: Recursion | `recursion-base-cases` |
| 19 | `call-stack` | Call Stack | M5: Recursion | `recursive-calls` |
| 20 | `recursive-problem-solving` | Recursive Problem Solving | M5: Recursion | `call-stack`, `array-traversal` |
| 21 | `merge-sort` | Merge Sort | M4: Sorting | `recursive-problem-solving`, `insertion-sort` |
| 22 | `quick-sort` | Quick Sort | M4: Sorting | `recursive-problem-solving`, `insertion-sort` |
| 23 | `singly-linked-list` | Singly Linked Lists | M6: Linked Lists | `array-fundamentals` |
| 24 | `doubly-linked-list` | Doubly Linked Lists | M6: Linked Lists | `singly-linked-list` |
| 25 | `circular-linked-list` | Circular Linked Lists | M6: Linked Lists | `singly-linked-list` |
| 26 | `stack-operations` | Stack Operations | M7: Stacks & Queues | `array-fundamentals`, `singly-linked-list` |
| 27 | `queue-operations` | Queue Operations | M7: Stacks & Queues | `array-fundamentals`, `singly-linked-list` |
| 28 | `circular-queue` | Circular Queues | M7: Stacks & Queues | `queue-operations` |
| 29 | `deque` | Deques | M7: Stacks & Queues | `circular-queue` |
| 30 | `stack-queue-applications` | Stack & Queue Applications | M7: Stacks & Queues | `stack-operations`, `queue-operations` |
| 31 | `hash-functions` | Hash Functions | M8: Hashing | `array-fundamentals`, `asymptotic-notation` |
| 32 | `hash-tables` | Hash Tables | M8: Hashing | `hash-functions` |
| 33 | `collision-handling` | Collision Handling | M8: Hashing | `hash-tables`, `singly-linked-list` |
| 34 | `binary-trees` | Binary Trees | M9: Trees & Heaps | `doubly-linked-list`, `recursive-problem-solving` |
| 35 | `tree-traversals` | Tree Traversals | M9: Trees & Heaps | `binary-trees`, `stack-operations`, `queue-operations` |
| 36 | `binary-search-trees` | Binary Search Trees | M9: Trees & Heaps | `tree-traversals`, `binary-search` |
| 37 | `heaps` | Heaps | M9: Trees & Heaps | `binary-trees`, `array-traversal` |
| 38 | `priority-queues` | Priority Queues | M9: Trees & Heaps | `heaps` |
| 39 | `greedy-algorithms` | Greedy Algorithms | M11: Techniques | `asymptotic-notation`, `quick-sort` |
| 40 | `disjoint-set-union` | Disjoint Set Union | M12: Advanced DSA | `array-traversal`, `tree-traversals` |
| 41 | `graph-representations` | Graph Representations | M10: Graphs | `array-traversal`, `singly-linked-list` |
| 42 | `breadth-first-search` | Breadth-First Search | M10: Graphs | `graph-representations`, `queue-operations` |
| 43 | `depth-first-search` | Depth-First Search | M10: Graphs | `graph-representations`, `stack-operations`, `recursive-problem-solving` |
| 44 | `dijkstra-algorithm` | Dijkstra's Algorithm | M10: Graphs | `breadth-first-search`, `priority-queues`, `greedy-algorithms` |
| 45 | `prim-algorithm` | Prim's Algorithm | M10: Graphs | `graph-representations`, `priority-queues`, `greedy-algorithms` |
| 46 | `kruskal-algorithm` | Kruskal's Algorithm | M10: Graphs | `graph-representations`, `disjoint-set-union`, `greedy-algorithms`, `merge-sort` |
| 47 | `backtracking` | Backtracking | M11: Techniques | `recursive-problem-solving`, `depth-first-search` |
| 48 | `dynamic-programming` | Dynamic Programming | M11: Techniques | `recursive-problem-solving`, `greedy-algorithms` |
| 49 | `tries` | Tries | M12: Advanced DSA | `string-operations`, `tree-traversals` |
| 50 | `bit-manipulation` | Bit Manipulation | M12: Advanced DSA | `asymptotic-notation`, `array-traversal` |

*(The numbered rows 1–50 above form a valid topological learning sequence with zero cycles and all cross-module prerequisites satisfied.)*

---

## 3. Content Schema (`content/concepts/<module>/<slug>.json`)
Strict Pydantic `ConceptContentSchema` validates:
- Identity & taxonomy: `id`, `slug`, `title`, `module_slug`, `difficulty` (`beginner` | `intermediate` | `advanced`), `prerequisites`, `content_version` (SemVer), `previous_slug`, `next_slug`.
- Applicability flags: `is_theoretical` (bool), `requires_visualization` (bool), `requires_coding_practice` (bool).
- Educational body: `learning_objectives`, `introduction`, `real_world_examples`, `working_principle`, `algorithm_explanation`, `pseudocode`, `examples` (`c`, `cpp`, `java`, `python` with `code`, `sample_input`, `sample_output`), `dry_run` (structured step table), `complexity` (`best`, `average`, `worst`, `auxiliary_space`), `advantages`, `limitations`, `common_mistakes`, `practice_prompts`.
- Future refs: `visualization_config_ref`, `code_mentor_ref`, `viva_question_bank_ref`.
- **Guest Practice Bank**: Stored in `content/quizzes/guest/<slug>.json` (separate from private registered student assessment banks).

---

## 4. Refined Database Schema (Forward Migration `0006_dsa_learning_system`)

1. `curriculum_modules` (`id`, `slug` unique, `title`, `description`, `order_index`, `is_active`, timestamps)
2. `concepts` (`id`, `module_id` FK, `slug` unique, `title`, `difficulty`, `order_index`, `content_version`, `is_theoretical`, `requires_visualization`, `requires_coding_practice`, `is_active`, timestamps)
3. `concept_prerequisites` (`concept_id` FK, `prerequisite_concept_id` FK, PK `(concept_id, prerequisite_concept_id)`, `CHECK (concept_id <> prerequisite_concept_id)`)
4. `quiz_versions` (`id`, `concept_id` FK, `version_number` int, `passing_score_percent` int default `70`, `question_count` int default `10`, `is_active` bool, `created_at`, `UNIQUE (concept_id, version_number)`) — immutable once published.
5. `quiz_questions` (`id`, `quiz_version_id` FK, `stable_key` str, `order_index` int, `prompt` text, `options_json` (`[{option_id, text}]`), `correct_option_id` str, `explanation` text, `UNIQUE (quiz_version_id, stable_key)`) — **never exposed to guest or unsubmitted student GET endpoints**.
6. `student_concept_progress` (`id`, `user_id` FK `users.id`, `institution_id` FK `institutions.id`, `concept_id` FK `concepts.id`, `theory_completed_at`, `visualization_completed_at`, `quiz_passed_at`, `coding_completed_at`, `viva_completed_at`, `best_quiz_score`, `last_accessed_at`, `UNIQUE (user_id, concept_id)`) — availability (`locked` / `available`) is **derived server-side** from `concept_prerequisites` + `student_concept_progress`, never stored as a mutable client flag!
7. `student_quiz_attempts` (`id`, `user_id` FK, `institution_id` FK, `quiz_version_id` FK, `idempotency_key` str, `question_order_json`, `option_order_json`, `submitted_answers_json`, `score_percent` int, `correct_count` int, `passed` bool, `submitted_at`, `UNIQUE (user_id, quiz_version_id, idempotency_key)`).
8. `student_quiz_sessions` (`id`, `user_id` FK, `institution_id` FK, `quiz_version_id` FK, `question_order_json`, `option_order_json`, `created_at`, `consumed_at`) — binds randomized stable question/option IDs server-side per attempt so grading never trusts client-supplied option indexes.

---

## 5. Interim Progression Policy
- **Milestone 6 Interim Unlocking**: `theory_completed_at IS NOT NULL` AND `best_quiz_score >= 70` (7/10) unlocks the next dependent concepts in the DAG and displays **"Theory and Quiz Completed"** (status: `in_progress`, never `completed`, zero XP/marks awarded).
- **Final Verified Completion** (Milestone 12): Requires Theory + Quiz >= 70% + Visualization (if `requires_visualization`) + Coding Practice (if `requires_coding_practice`) + Viva Assessment.

---

## 6. API Endpoint Contracts (`/api/v1/learning/*`)
- `GET /api/v1/learning/modules` (Public): Ordered active modules & concept counts.
- `GET /api/v1/learning/modules/{slug}` (Public): Module details & concept summaries.
- `GET /api/v1/learning/concepts/{slug}` (Public): Full educational content from validated `content/` JSON.
- `GET /api/v1/learning/search` (Public): Paginated search (`q`, `module`, `difficulty`, `page`, `page_size`).
- `GET /api/v1/learning/guest/concepts/{slug}/quiz` (Public): Guest practice quiz bundle (separate from student assessment bank).
- `GET /api/v1/learning/student/roadmap` (Student): Full DAG with derived `locked` / `available` / `theory_and_quiz_completed` / `completed` states.
- `GET /api/v1/learning/student/continue` (Student): Most recent in-progress or next available concept.
- `POST /api/v1/learning/student/concepts/{slug}/theory-complete` (Student + CSRF): Verifies prerequisite availability, records `theory_completed_at` atomically.
- `POST /api/v1/learning/student/concepts/{slug}/quiz/start` (Student + CSRF): Verifies prerequisite availability, creates `student_quiz_sessions` with randomized `question_id` & `option_id` order (no `correct_option_id` or `explanation`).
- `POST /api/v1/learning/student/concepts/{slug}/quiz/submit` (Student + CSRF + Rate Limit): Grades deterministically by `question_id` + `option_id`, enforces `idempotency_key`, updates `best_quiz_score` / `quiz_passed_at` if `>= 7/10`, returns score + per-question explanations.
- `GET /api/v1/learning/student/concepts/{slug}/quiz/attempts` (Student): Paginated attempt history.

---

## 7. Phase 6.2 Implementation Plan
1. Create `content/curriculum/modules.json` and `backend/app/schemas/learning_content.py` (strict Pydantic content & DAG validator).
2. Create `backend/scripts/validate_content.py` (checks duplicate slugs, prerequisite DAG acyclicity, broken prev/next refs, required sections, and executes C/C++/Java/Python code examples against sample I/O).
3. Author initial Module 1–2 concept JSONs and guest practice quiz JSONs to validate the pipeline end-to-end before Phase 6.3 database migration (`0006`).

---

## 8. Phase 6.3 Implementation Status (Database & Backend Learning API Foundation)
- **Migration**: `0006_dsa_learning_system` (creates `curriculum_modules`, `concepts`, `concept_prerequisites`, `quiz_versions`, `quiz_questions`, `student_concept_progress`, `student_quiz_attempts`, `student_quiz_sessions`).
- **Content Packaging**: `docker-compose.yml` mounts `./content:/content:ro` with `CONTENT_ROOT=/content`; `Settings.resolved_content_root` resolves Docker, local dev, and CI paths.
- **Curriculum Sync**: `python -m scripts.sync_curriculum [--dry-run]` validates `content/curriculum/modules.json` and authored concept JSONs, then idempotently synchronizes 12 modules, 50 concepts (10 authored, 40 pending), and 85 prerequisite edges inside a single `UnitOfWork`.
- **Implemented Read APIs**:
  - Public: `GET /api/v1/learning/modules`, `GET /api/v1/learning/modules/{module_slug}`, `GET /api/v1/learning/concepts/{concept_slug}`, `GET /api/v1/learning/concepts/{concept_slug}/prerequisites`, `GET /api/v1/learning/search`
  - Student (`require_roles("student")`): `GET /api/v1/learning/student/roadmap`, `GET /api/v1/learning/student/progress`, `GET /api/v1/learning/student/continue`
- **Deferred to Phase 6.4+**: Theory completion & quiz start/submit/attempt endpoints, guest IndexedDB progress, and frontend learning pages.

---

## 9. Phase 6.4 & 6.5 Frontend Learning UI Status
- **Roadmap Routes (Phase 6.4)**: `/student/concepts` and `/guest/concepts` sharing `LearningRoadmap` inside `AppShell`.
- **Dynamic Concept Detail Routes (Phase 6.5)**: `/student/concepts/[slug]` and `/guest/concepts/[slug]` sharing `ConceptDetailView` and `ConceptContentRenderer`.
- **Educational Content Rendering**: Dynamically builds Table of Contents from present sections, supports theoretical concepts without fabricating code/dry-run/complexity, renders read-only C/C++/Java/Python tabs (`<pre><code>` with `JetBrains Mono` and copy-code feedback), dry-run table, complexity cards, and previous/next navigation.
- **Eligibility & Boundaries**: Student mode enforces `student` role + backend-derived `locked` / `pending` / `available` states; Guest mode uses only public endpoints; all future interactive tools (visualization, compiler, Code Mentor, quiz, viva, theory completion) remain disabled placeholders.

---

## 10. Phase 6.6 Curriculum Completion Status
- **Complete Curriculum**: `12` modules, `50` registered concepts, `50` authored concepts (`0` pending), `85` prerequisite edges.
- **Theoretical vs Executable**: `5` theoretical concepts (`intro-data-structures`, `intro-algorithms`, `time-complexity`, `space-complexity`, `asymptotic-notation`) and `45` executable concepts (`180` verified C, C++, Java, and Python examples).
- **Strict Validation & Sync**: `validate_curriculum(..., strict_release=True)` passes with zero pending concepts, and `python -m scripts.sync_curriculum` idempotently synchronizes all 50 authored concepts while preserving existing module/concept UUIDs and prerequisite edges.

---

## 11. Phase 6.7 Quiz Engine Status
- **Question Banks**: `500` student MCQs (`content/quizzes/student/{module}/{concept}.json`) and `500` separate guest practice MCQs (`content/quizzes/guest/{module}/{concept}.json`), validated by `python -m scripts.validate_quizzes --bank both`.
- **Versioning & Sync**: `python -m scripts.sync_quizzes [--dry-run]` syncs immutable `QuizVersion` and `QuizQuestion` records into PostgreSQL (`ConflictError` if a published version differs).
- **Student Quiz APIs** (`require_roles("student")` + CSRF + Redis rate limit on submit):
  - `POST /api/v1/learning/student/concepts/{slug}/quiz/start`
  - `POST /api/v1/learning/student/concepts/{slug}/quiz/submit` (idempotent, anti-replay `FOR UPDATE`, 70% passing threshold, no timer, unlimited retries)
  - `GET /api/v1/learning/student/concepts/{slug}/quiz/attempts`
  - `GET /api/v1/learning/student/quiz/attempts/{attempt_id}`
- **Guest Practice API**: `GET /api/v1/learning/guest/concepts/{slug}/quiz` (public, zero DB writes).
- **Frontend Routes**: `/student/concepts/[slug]/quiz` and `/guest/concepts/[slug]/quiz`.
- **Formative Assessment Note**: Unlimited retries with post-submission explanations are designed for formative practice, not high-stakes proctored exams.

---

## 12. Phase 6.8 Student and Guest Learning Progress
- **Authoritative Student Progress (PostgreSQL)**: Stored in `student_concept_progress` (`0006_dsa_learning_system`), scoped by `(institution_id, user_id, concept_id)` with `INSERT ... ON CONFLICT DO NOTHING` + `SELECT ... FOR UPDATE` row locking for concurrency safety.
- **Progress State Model**: `available`, `in_progress`, `theory_and_quiz_completed` (`"Theory and Quiz Completed"` when `theory_completed_at IS NOT NULL AND best_quiz_score >= 70`), `completed` (reserved for future full milestone completion including visualization/coding/viva), `locked`, and `pending`.
- **Theory Completion (`POST /api/v1/learning/student/concepts/{slug}/theory-complete`)**: Student-only, CSRF-protected, Redis rate-limited, prerequisite-checked, and idempotent (preserves original `theory_completed_at` on duplicate requests). Theory completion is learner-confirmed without reading timers.
- **Quiz Progress & Best Score Rules**: `StudentQuizService.submit_quiz` atomically updates `student_concept_progress` in the same `UnitOfWork` as attempt persistence and session consumption. `best_quiz_score` is monotonic (`MAX` across server-graded attempts, never regressing on lower-scoring retries) and preserves historical attempts and their original `QuizVersion`.
- **Attempt Reconciliation (`python -m scripts.reconcile_progress [--dry-run]`)**: Transactional, idempotent reconciliation of historical `student_quiz_attempts` into `student_concept_progress` without fabricating `theory_completed_at`, marks, or XP.
- **Summary & Resume Learning (`GET /api/v1/learning/student/progress`, `GET /api/v1/learning/student/continue`)**: Returns `quizzes_attempted_concepts`, `average_best_quiz_score` (over attempted concepts only; `null` when 0 attempted), `completion_percent` (`theory_and_quiz_completed / authored_concepts * 100`), `recent_activity`, and deterministic `continue_learning` (`continue_studying`, `continue_to_quiz`, `start_next_concept`, or `all_eligible_concepts_completed`, never recommending `locked` or `pending` concepts).
- **Guest Progress (IndexedDB)**: Browser-local versioned IndexedDB (`dsa-virtual-lab-guest-progress`, v1, store `conceptProgress`) with `BroadcastChannel` multi-tab sync, local theory completion, local quiz attempt history (`"Local practice results"`), monotonic `bestQuizScore`, graceful degradation when IndexedDB is unavailable, and explicit-confirmation reset (`resetGuestProgress()`).
- **Strict Isolation**: Guest mode uses IndexedDB only and never calls `/api/v1/learning/student/*`; student mode uses PostgreSQL only; guest progress is never synced to PostgreSQL or merged on login; logging out clears private in-memory student state.
- **Phase 6.9 Readiness**: Sequential unlocking verification and end-to-end integration testing build directly on `StudentLearningService` eligibility and `student_concept_progress` without schema changes.

---

## 13. Phase 6.9 Sequential Unlocking and Integration
- **Authoritative Server-Side Locking**:
  - `GET /api/v1/learning/student/concepts/{concept_slug}` enforces prerequisite completion before returning any educational content (`403` `CONCEPT_LOCKED` when locked).
  - `POST /api/v1/learning/student/concepts/{concept_slug}/theory-complete` and `POST /api/v1/learning/student/concepts/{concept_slug}/quiz/start` enforce the same prerequisite eligibility (`theory_completed_at IS NOT NULL AND best_quiz_score >= 70` for every prerequisite).
- **Unlocking Feedback**: `StudentTheoryCompleteResponse` and `StudentQuizSubmitResponse` return `newly_unlocked_concepts`, rendered in `TheoryCompletionCard` and `QuizResult` as `"Unlocked Next:"` links.
- **Direct URL Protection & Guest Isolation**: Student concept pages fetch `/learning/student/concepts/{slug}` and render `Concept Locked` with `PrerequisitePanel` on `403 CONCEPT_LOCKED` without leaking content. Guest mode remains unblocked on public endpoints and browser-local IndexedDB.
- **50-Concept DAG Verification**: `tests/test_sequential_unlocking.py` walks all 50 authored concepts in topological order end-to-end, verifying all 85 prerequisite edges, multi-prerequisite fan-in unlocking, 100% interim completion (`completed_concepts == 0`), and cross-institution isolation.
