import base64
import hashlib
import hmac
import io
import secrets
import time

import pyotp
import qrcode
import qrcode.image.svg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

MAX_PASSWORD_BYTES = 512
MIN_NEW_PASSWORD_LENGTH = 12
MAX_NEW_PASSWORD_LENGTH = 128

_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Precomputed at import time so nonexistent-account login attempts incur real Argon2id cost.
DUMMY_PASSWORD_HASH: str = _PASSWORD_HASHER.hash("dummy-timing-resistant-placeholder-secret")

_RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def validate_new_password_policy(password: str) -> None:
    """Enforce 12-128 char and <=512 UTF-8 byte limits without altering whitespace."""
    if len(password) < MIN_NEW_PASSWORD_LENGTH or len(password) > MAX_NEW_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be between {MIN_NEW_PASSWORD_LENGTH} and "
            f"{MAX_NEW_PASSWORD_LENGTH} characters"
        )
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds maximum allowed byte length")


def hash_password(password: str) -> str:
    """Hash a password with Argon2id without trimming or normalizing characters."""
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds maximum allowed byte length")
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, stored_hash: str | None) -> tuple[bool, bool]:
    """Verify password against Argon2id hash (or dummy hash).

    Returns (is_valid, needs_rehash). Never strips or normalizes password.
    """
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return False, False
    target_hash = stored_hash or DUMMY_PASSWORD_HASH
    try:
        ok = _PASSWORD_HASHER.verify(target_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False
    if not ok or stored_hash is None:
        return False, False
    return True, _PASSWORD_HASHER.check_needs_rehash(stored_hash)


def generate_opaque_token(num_bytes: int = 32) -> str:
    """Generate a URL-safe cryptographically random token (>=256 bits)."""
    return secrets.token_urlsafe(num_bytes)


def hmac_digest(raw_value: str, secret: str) -> str:
    """Compute hex HMAC-SHA256 digest for session, token, or CSRF storage."""
    return hmac.new(secret.encode("utf-8"), raw_value.encode("utf-8"), hashlib.sha256).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def sha256_key_part(raw_value: str) -> str:
    """Hash an identifier before placing it into a Redis rate-limit key."""
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()[:32]


def _get_fernet(key: str) -> Fernet:
    raw = key.encode("utf-8")
    try:
        decoded = base64.urlsafe_b64decode(raw)
        if len(decoded) != 32:
            raise ValueError("Fernet key must decode to 32 bytes")
    except Exception as exc:
        raise RuntimeError("Invalid MFA_ENCRYPTION_KEY configuration") from exc
    return Fernet(raw)


def encrypt_totp_secret(secret: str, key: str) -> str:
    return _get_fernet(key).encrypt(secret.encode("utf-8")).decode("utf-8")


def decrypt_totp_secret(token: str, key: str) -> str:
    try:
        return _get_fernet(key).decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Failed to decrypt TOTP secret") from exc


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def build_totp_provisioning_uri(
    secret: str, account_label: str, issuer: str = "DSA VIRTUAL LAB"
) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=account_label, issuer_name=issuer)


def generate_totp_qr_svg(provisioning_uri: str) -> str:
    img = qrcode.make(provisioning_uri, image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8")


def verify_totp_with_replay_check(
    secret: str,
    code: str,
    last_verified_step: int | None,
    *,
    now_ts: float | None = None,
    valid_window: int = 1,
) -> tuple[bool, int | None]:
    """Verify 6-digit TOTP within +-valid_window steps and reject replayed/older steps."""
    cleaned = code.strip()
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False, None

    totp = pyotp.TOTP(secret)
    ts = int(now_ts if now_ts is not None else time.time())
    current_step = ts // totp.interval

    for offset in range(-valid_window, valid_window + 1):
        candidate_step = current_step + offset
        if candidate_step < 0:
            continue
        expected = totp.at(candidate_step * totp.interval)
        if hmac.compare_digest(cleaned, expected):
            if last_verified_step is not None and candidate_step <= last_verified_step:
                return False, None
            return True, candidate_step

    return False, None


def generate_recovery_codes(count: int = 8) -> list[str]:
    """Generate high-entropy single-use recovery codes (XXXX-XXXX)."""
    codes: list[str] = []
    for _ in range(count):
        left = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(4))
        right = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(4))
        codes.append(f"{left}-{right}")
    return codes
