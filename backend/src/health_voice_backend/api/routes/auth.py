"""Authentication endpoints backed by PostgreSQL `users` table."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from health_voice_backend.api.dependencies import SettingsDep, UserRepositoryDep
from health_voice_backend.core.auth import (
    AuthenticatedUser,
    create_access_token,
)
from health_voice_backend.core.responses import ApiResponse, ok
from health_voice_backend.core.security import require_authenticated_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class LoginData(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthenticatedUser


@router.post("/login", response_model=ApiResponse[LoginData])
async def login(
    payload: LoginRequest,
    settings: SettingsDep,
    user_repo: UserRepositoryDep,
) -> ApiResponse[LoginData]:
    """Authenticate against PostgreSQL `users` and issue a signed Bearer token."""
    user = user_repo.authenticate(email=payload.email, password=payload.password)
    token = create_access_token(user, settings)
    return ok(
        data=LoginData(access_token=token, user=user),
        message=f"Signed in as {user.full_name}.",
    )


@router.get("/me", response_model=ApiResponse[AuthenticatedUser])
async def current_user(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> ApiResponse[AuthenticatedUser]:
    """Return the currently authenticated clinic user from Bearer token."""
    return ok(data=user, message="Authenticated session active.")
