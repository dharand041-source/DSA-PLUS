from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import create_engine, text

from app.core.config import get_settings

router = APIRouter(tags=["Health"])


def check_postgres(database_url: str, timeout_seconds: float) -> bool:
    """Verify PostgreSQL connectivity using a bounded connection timeout."""
    engine = None
    try:
        connect_timeout = max(1, int(timeout_seconds))
        engine = create_engine(
            database_url,
            pool_pre_ping=False,
            connect_args={"connect_timeout": connect_timeout},
        )
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
    finally:
        if engine is not None:
            engine.dispose()


def check_redis(redis_url: str, timeout_seconds: float) -> bool:
    """Verify Redis connectivity using bounded socket and connect timeouts."""
    client = None
    try:
        client = Redis.from_url(
            redis_url,
            socket_connect_timeout=timeout_seconds,
            socket_timeout=timeout_seconds,
        )
        return bool(client.ping())
    except Exception:
        return False
    finally:
        if client is not None:
            client.close()


@router.get("/health", status_code=status.HTTP_200_OK)
def health_check() -> dict[str, str]:
    """Liveness probe: confirms the FastAPI process is running."""
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "version": settings.app_version,
    }


@router.get("/ready", status_code=status.HTTP_200_OK)
def readiness_check() -> JSONResponse:
    """Readiness probe: verifies bounded-timeout connectivity to PostgreSQL and Redis."""
    settings = get_settings()
    pg_ok = check_postgres(settings.database_url, settings.readiness_timeout_seconds)
    redis_ok = check_redis(settings.redis_url, settings.readiness_timeout_seconds)

    checks = {
        "postgres": "up" if pg_ok else "down",
        "redis": "up" if redis_ok else "down",
    }

    if pg_ok and redis_ok:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready", "checks": checks},
        )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "unavailable", "checks": checks},
    )
