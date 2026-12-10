"""Stateless HMAC-SHA256 Bearer authentication service (zero external JWT bloat).

Supports production-ready staff & clinical admin login with configurable
credentials in `.env` and constant-time secret verification.
"""

import base64
import hashlib
import hmac
import json
import time
from typing import Literal

from pydantic import BaseModel

from health_voice_backend.core.config import Settings
from health_voice_backend.core.exceptions import AuthenticationError

UserRole = Literal["health_worker", "clinical_admin"]


class AuthenticatedUser(BaseModel):
    """Authenticated clinic staff or clinical admin identity."""

    email: str
    full_name: str
    role: UserRole


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def authenticate_credentials(
    *,
    email: str,
    password: str,
    settings: Settings,
) -> AuthenticatedUser:
    """Validate email and password against configured clinic accounts."""
    normalized_email = email.strip().lower()
    accounts: tuple[tuple[str, str, str, UserRole], ...] = (
        (
            settings.default_admin_email.strip().lower(),
            settings.default_admin_password.get_secret_value(),
            "Dr. Amara Okafor",
            "clinical_admin",
        ),
        (
            settings.default_staff_email.strip().lower(),
            settings.default_staff_password.get_secret_value(),
            "Nurse Chidi Eze",
            "health_worker",
        ),
    )

    for acct_email, acct_password, full_name, role in accounts:
        email_ok = hmac.compare_digest(normalized_email, acct_email)
        password_ok = hmac.compare_digest(password, acct_password)
        if email_ok and password_ok:
            return AuthenticatedUser(email=acct_email, full_name=full_name, role=role)

    raise AuthenticationError("Invalid clinic email or password.")


def create_access_token(user: AuthenticatedUser, settings: Settings) -> str:
    """Issue a signed HMAC-SHA256 Bearer token with expiration."""
    now = int(time.time())
    payload = {
        "sub": user.email,
        "name": user.full_name,
        "role": user.role,
        "iat": now,
        "exp": now + settings.auth_token_ttl_minutes * 60,
    }
    encoded_payload = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    secret = settings.auth_secret_key.get_secret_value().encode("utf-8")
    sig = hmac.new(secret, encoded_payload.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded_payload}.{_b64url_encode(sig)}"


def verify_access_token(token: str, settings: Settings) -> AuthenticatedUser:
    """Verify Bearer token signature and expiration; return AuthenticatedUser."""
    parts = token.strip().split(".")
    if len(parts) != 2:
        raise AuthenticationError("Malformed authentication token.")

    encoded_payload, encoded_sig = parts
    secret = settings.auth_secret_key.get_secret_value().encode("utf-8")
    expected_sig = _b64url_encode(
        hmac.new(secret, encoded_payload.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(encoded_sig, expected_sig):
        raise AuthenticationError("Invalid authentication token signature.")

    try:
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except Exception as exc:
        raise AuthenticationError("Corrupted authentication token payload.") from exc

    exp = int(payload.get("exp", 0))
    if exp <= int(time.time()):
        raise AuthenticationError("Session expired. Please sign in again.")

    role = payload.get("role")
    if role not in ("health_worker", "clinical_admin"):
        raise AuthenticationError("Invalid role claim in token.")

    return AuthenticatedUser(
        email=str(payload.get("sub", "")),
        full_name=str(payload.get("name", "")),
        role=role,
    )
