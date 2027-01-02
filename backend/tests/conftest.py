import os
import subprocess
import sys

import pytest

from tests.test_quiz_engine import pg_engine, quiz_env  # noqa: F401


@pytest.fixture(scope="session", autouse=True)
def ensure_disposable_test_schema() -> None:
    """Ensure the disposable test database is migrated to Alembic head before any tests run."""
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        return
    db_name = url.rsplit("/", 1)[-1].split("?")[0]
    if "test" not in db_name.lower():
        raise RuntimeError(f"Refusing to migrate non-test database: {db_name}")
    subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"db_url={url}", "upgrade", "head"],
        check=True,
    )
