"""Role-Based Access Control (RBAC) integrating signed Bearer tokens + header fallback.

Roles:
- `health_worker`: read guidelines and query clinical decision support.
- `clinical_admin`: upload and delete approved clinical guideline PDFs.
"""

import hmac
from typing import Annotated

from fastapi import Depends, Header

from health_voice_backend.core.auth import (
    AuthenticatedUser,
    UserRole,
    verify_access_token,
)
from health_voice_backend.core.config import Settings, get_settings
from health_voice_backend.core.exceptions import AuthenticationError, AuthorizationError


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    raise AuthenticationError("Invalid Authorization header format. Expected 'Bearer <token>'.")


def get_optional_user(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> AuthenticatedUser | None:
    """Verify and return the authenticated user when a Bearer token is supplied."""
    token = _extract_bearer_token(authorization)
    if not token:
        return None
    return verify_access_token(token, settings)


def require_authenticated_user(
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)],
) -> AuthenticatedUser:
    """Require a valid signed Bearer token."""
    if user is None:
        raise AuthenticationError("Authentication required. Please sign in.")
    return user


def get_current_role(
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)],
    x_user_role: Annotated[str | None, Header(alias="X-User-Role")] = None,
) -> UserRole:
    """Resolve caller role from verified Bearer token, or fallback X-User-Role header."""
    if user is not None:
        return user.role

    normalized = (x_user_role or "health_worker").strip().lower()
    if normalized == "clinical_admin":
        return "clinical_admin"
    if normalized == "health_worker":
        return "health_worker"
    raise AuthorizationError(
        f"Unknown role '{normalized}'. Allowed roles: 'health_worker', 'clinical_admin'."
    )


def require_clinical_admin(
    settings: Annotated[Settings, Depends(get_settings)],
    role: Annotated[UserRole, Depends(get_current_role)],
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)],
    x_admin_key: Annotated[str | None, Header(alias="X-Admin-Key")] = None,
) -> UserRole:
    """Enforce that only clinical_admin can ingest or delete approved clinical guidelines."""
    if not settings.rbac_enforced:
        return role

    if role != "clinical_admin":
        raise AuthorizationError(
            "Clinical admin role required to modify approved guidelines."
        )

    # Signed clinical_admin Bearer token is already cryptographically authenticated;
    # for unauthenticated header-only callers, also enforce ADMIN_API_KEY when set.
    if (
        user is None
        and settings.admin_api_key
        and settings.admin_api_key.get_secret_value().strip()
    ):
        expected = settings.admin_api_key.get_secret_value().strip()
        provided = (x_admin_key or "").strip()
        if not provided or not hmac.compare_digest(provided, expected):
            raise AuthorizationError("Valid 'X-Admin-Key' header is required for admin actions.")

    return role
