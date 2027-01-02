import argparse
import json
import sys
from pathlib import Path

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.services.quiz import QuizSyncService
from scripts.validate_quizzes import QuizValidationError, validate_quiz_bank


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate and synchronize student quiz banks into PostgreSQL."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and compute sync changes without committing.",
    )
    parser.add_argument(
        "--content-root",
        type=Path,
        default=None,
        help="Optional override path for content/ directory.",
    )
    args = parser.parse_args()

    content_root = args.content_root or get_settings().resolved_content_root
    try:
        validate_quiz_bank(content_root, bank="student")
    except QuizValidationError as exc:
        print(f"Student quiz validation failed: {exc}", file=sys.stderr)
        return 1

    session_factory = get_session_factory()
    with session_factory() as db:
        result = QuizSyncService.sync(db, content_root=content_root, dry_run=args.dry_run)

    print(json.dumps(result.model_dump(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
