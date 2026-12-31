import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import validate_new_password_policy


class AuthInputSchema(BaseModel):
    """Strict schema that preserves exact password whitespace while forbidding extra fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class RoleAssignmentSummary(BaseModel):
    user_role_id: uuid.UUID
    role: str
    scope_level: str
    institution_id: uuid.UUID | None
    department_id: uuid.UUID | None


class AuthUserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    institution_id: uuid.UUID | None
    department_id: uuid.UUID | None
    active_role: RoleAssignmentSummary
    available_roles: list[RoleAssignmentSummary]
    mfa_enabled: bool


class LoginRequest(AuthInputSchema):
    identifier: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("identifier")
    @classmethod
    def strip_identifier(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Identifier cannot be blank")
        return cleaned


class LoginResponse(BaseModel):
    status: Literal["authenticated", "mfa_required", "mfa_enrollment_required"]
    user: AuthUserResponse | None = None
    csrf_token: str | None = None


class ActivateAccountRequest(AuthInputSchema):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("token")
    @classmethod
    def strip_token(cls, value: str) -> str:
        return value.strip()

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        validate_new_password_policy(value)
        return value


class ActivateAccountResponse(BaseModel):
    status: Literal["activated", "mfa_enrollment_required"]
    message: str


class PasswordForgotRequest(AuthInputSchema):
    identifier: str = Field(min_length=1, max_length=255)

    @field_validator("identifier")
    @classmethod
    def strip_identifier(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Identifier cannot be blank")
        return cleaned


class PasswordResetRequest(AuthInputSchema):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("token")
    @classmethod
    def strip_token(cls, value: str) -> str:
        return value.strip()

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        validate_new_password_policy(value)
        return value


class PasswordChangeRequest(AuthInputSchema):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        validate_new_password_policy(value)
        return value


class RoleSwitchRequest(AuthInputSchema):
    user_role_id: uuid.UUID


class MfaEnrollStartResponse(BaseModel):
    manual_key: str
    provisioning_uri: str
    qr_svg: str


class MfaCodeVerifyRequest(AuthInputSchema):
    code: str = Field(min_length=6, max_length=16)

    @field_validator("code")
    @classmethod
    def strip_code(cls, value: str) -> str:
        return value.strip()


class MfaEnrollConfirmResponse(BaseModel):
    status: Literal["authenticated"]
    user: AuthUserResponse
    csrf_token: str
    recovery_codes: list[str]


class MfaRecoveryVerifyRequest(AuthInputSchema):
    recovery_code: str = Field(min_length=6, max_length=32)

    @field_validator("recovery_code")
    @classmethod
    def normalize_recovery_code(cls, value: str) -> str:
        return value.strip().upper()


class MessageResponse(BaseModel):
    message: str
