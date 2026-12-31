from dataclasses import dataclass
from typing import Protocol

from fastapi import status

from app.core.exceptions import AppError


class DeliveryUnavailableError(AppError):
    def __init__(self) -> None:
        super().__init__(
            "Out-of-band token delivery is not configured in this environment.",
            code="DELIVERY_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class TokenDeliveryService(Protocol):
    """Abstract out-of-band delivery interface for activation and recovery tokens."""

    def deliver_activation_token(self, *, recipient_email: str, raw_token: str) -> None: ...

    def deliver_password_recovery_token(self, *, recipient_email: str, raw_token: str) -> None: ...


class UnconfiguredTokenDeliveryService:
    """Fail-closed production delivery service when no SMTP provider is configured."""

    def deliver_activation_token(self, *, recipient_email: str, raw_token: str) -> None:
        raise DeliveryUnavailableError()

    def deliver_password_recovery_token(self, *, recipient_email: str, raw_token: str) -> None:
        raise DeliveryUnavailableError()


@dataclass(frozen=True, slots=True)
class DeliveredTokenRecord:
    purpose: str
    recipient_email: str
    raw_token: str


class InMemoryTokenDeliverySink:
    """Isolated test-only in-memory delivery sink (never enabled in production)."""

    def __init__(self) -> None:
        self.records: list[DeliveredTokenRecord] = []

    def deliver_activation_token(self, *, recipient_email: str, raw_token: str) -> None:
        self.records.append(
            DeliveredTokenRecord(
                purpose="activation",
                recipient_email=recipient_email,
                raw_token=raw_token,
            )
        )

    def deliver_password_recovery_token(self, *, recipient_email: str, raw_token: str) -> None:
        self.records.append(
            DeliveredTokenRecord(
                purpose="password_recovery",
                recipient_email=recipient_email,
                raw_token=raw_token,
            )
        )
