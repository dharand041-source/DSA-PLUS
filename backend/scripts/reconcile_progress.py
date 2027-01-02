import argparse
import json

from app.db.session import get_session_factory
from app.services.learning import ProgressReconciliationService


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reconcile verified student quiz attempts into student_concept_progress."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect expected reconciliation changes without committing to PostgreSQL.",
    )
    args = parser.parse_args()

    session_factory = get_session_factory()
    db = session_factory()
    try:
        result = ProgressReconciliationService.reconcile(db, dry_run=args.dry_run)
        print(json.dumps(result.model_dump(mode="json"), indent=2))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
