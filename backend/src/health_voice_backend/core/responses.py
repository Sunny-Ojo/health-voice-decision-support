"""Standardized API response envelope (DRY + consistent client contract).

Every JSON endpoint returns `{status, message, data}` for both successes
and domain errors so frontend clients never guess payload shapes.
"""

from typing import Literal

from pydantic import BaseModel


class ApiResponse[T](BaseModel):
    """Consistent JSON envelope wrapping all API responses."""

    status: Literal["success", "error"] = "success"
    message: str = "OK"
    data: T | None = None


def ok[T](data: T, message: str = "OK") -> ApiResponse[T]:
    """Construct a standardized success response envelope."""
    return ApiResponse(status="success", message=message, data=data)


def error_envelope(message: str) -> dict[str, object]:
    """Construct a standardized error response dict for exception handlers."""
    return ApiResponse[None](status="error", message=message, data=None).model_dump()
