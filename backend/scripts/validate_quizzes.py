import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.learning_content import CurriculumRegistrySchema
from app.schemas.quiz_content import QuizBankFileSchema


class QuizValidationError(Exception):
    """Raised when student or guest quiz bank validation fails."""


def _safe_resolve_quiz_file(root: Path, bank: str, module_slug: str, concept_slug: str) -> Path:
    base = (root / "quizzes" / bank).resolve()
    candidate = base / module_slug / f"{concept_slug}.json"
    for p in (base, base / module_slug, candidate):
        if p.is_symlink():
            raise QuizValidationError(f"Symlink rejected in quiz path: {p}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(base):
        raise QuizValidationError(f"Path traversal rejected: {candidate}")
    if not resolved.exists():
        raise QuizValidationError(f"Missing {bank} quiz file for '{concept_slug}': {resolved}")
    return resolved


def validate_quiz_bank(
    content_root: Path,
    *,
    bank: str = "student",
    expected_concept_count: int = 50,
) -> list[QuizBankFileSchema]:
    registry_path = content_root / "curriculum" / "modules.json"
    if not registry_path.exists():
        raise QuizValidationError(f"Missing curriculum registry: {registry_path}")

    registry = CurriculumRegistrySchema.model_validate(
        json.loads(registry_path.read_text(encoding="utf-8"))
    )
    if len(registry.concepts) != expected_concept_count:
        raise QuizValidationError(
            f"Expected {expected_concept_count} concepts, found {len(registry.concepts)}"
        )

    parsed_files: list[QuizBankFileSchema] = []
    seen_global_keys: set[tuple[str, str]] = set()
    key_prefix = "sq-" if bank == "student" else "gq-"

    for entry in registry.concepts:
        q_path = _safe_resolve_quiz_file(content_root, bank, entry.module_slug, entry.slug)
        try:
            raw = json.loads(q_path.read_text(encoding="utf-8"))
            parsed = QuizBankFileSchema.model_validate(raw)
        except (json.JSONDecodeError, ValidationError, OSError) as exc:
            raise QuizValidationError(
                f"Invalid {bank} quiz file for '{entry.slug}': {exc}"
            ) from exc

        if parsed.concept_slug != entry.slug or parsed.module_slug != entry.module_slug:
            raise QuizValidationError(
                f"Concept/module mismatch in {bank} quiz for '{entry.slug}'"
            )

        for q in parsed.questions:
            if not q.stable_key.startswith(key_prefix):
                raise QuizValidationError(
                    f"Question '{q.stable_key}' in {bank} '{entry.slug}' "
                    f"must start with '{key_prefix}'"
                )
            scoped = (entry.slug, q.stable_key)
            if scoped in seen_global_keys:
                raise QuizValidationError(f"Duplicate key {scoped}")
            seen_global_keys.add(scoped)

        parsed_files.append(parsed)

    return parsed_files


def validate_student_and_guest_separation(
    student_files: list[QuizBankFileSchema],
    guest_files: list[QuizBankFileSchema],
) -> None:
    guest_by_slug = {f.concept_slug: f for f in guest_files}
    for s_file in student_files:
        g_file = guest_by_slug.get(s_file.concept_slug)
        if g_file is None:
            raise QuizValidationError(f"Missing guest quiz for '{s_file.concept_slug}'")
        s_keys = {q.stable_key for q in s_file.questions}
        g_keys = {q.stable_key for q in g_file.questions}
        if s_keys & g_keys:
            raise QuizValidationError(
                f"Student and guest keys overlap for '{s_file.concept_slug}'"
            )
        s_prompts = {q.prompt.casefold() for q in s_file.questions}
        g_prompts = {q.prompt.casefold() for q in g_file.questions}
        if s_prompts & g_prompts:
            raise QuizValidationError(
                f"Student and guest prompts overlap for '{s_file.concept_slug}'"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate student and guest DSA quiz banks.")
    parser.add_argument("--content-root", type=Path, default=None)
    parser.add_argument("--bank", choices=("student", "guest", "both"), default="both")
    args = parser.parse_args()

    root = args.content_root or get_settings().resolved_content_root
    try:
        if args.bank in ("student", "both"):
            student_files = validate_quiz_bank(root, bank="student")
            print(
                f"Student quiz bank valid: {len(student_files)} concepts, "
                f"{sum(len(f.questions) for f in student_files)} questions."
            )
        if args.bank in ("guest", "both"):
            guest_files = validate_quiz_bank(root, bank="guest")
            print(
                f"Guest quiz bank valid: {len(guest_files)} concepts, "
                f"{sum(len(f.questions) for f in guest_files)} questions."
            )
        if args.bank == "both":
            validate_student_and_guest_separation(student_files, guest_files)
            print("Student/guest separation verified.")
    except QuizValidationError as exc:
        print(f"Quiz validation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
