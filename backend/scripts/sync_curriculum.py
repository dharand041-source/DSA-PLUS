import argparse
import json
import sys
from pathlib import Path

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.services.learning import CurriculumSyncService
from scripts.validate_content import ContentValidationError, validate_curriculum


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate and synchronize DSA curriculum metadata into PostgreSQL."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and compute sync changes without committing to PostgreSQL.",
    )
    parser.add_argument(
        "--content-root",
        type=Path,
        default=None,
        help="Optional override path for the content/ directory.",
    )
    args = parser.parse_args()

    content_root = args.content_root or get_settings().resolved_content_root
    try:
        validate_curriculum(content_root, strict_release=False)
    except ContentValidationError as exc:
        print(f"Curriculum validation failed: {exc}", file=sys.stderr)
        return 1

    session_factory = get_session_factory()
    with session_factory() as db:
        result = CurriculumSyncService.sync(
            db,
            content_root=content_root,
            dry_run=args.dry_run,
        )

    print(json.dumps(result.model_dump(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
