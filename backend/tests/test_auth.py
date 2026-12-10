"""Tests for signed HMAC-SHA256 Bearer authentication and role-based access control."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from health_voice_backend.api.dependencies import (
    get_guideline_repository,
    get_user_repository,
)
from health_voice_backend.core.config import Settings, get_settings
from health_voice_backend.db.models import Base
from health_voice_backend.db.repositories import (
    PostgresGuidelineRepository,
    PostgresUserRepository,
)
from health_voice_backend.db.session import build_engine
from health_voice_backend.main import create_app


def _client() -> TestClient:
    settings = Settings(_env_file=None, app_env="test", database_url="sqlite:///:memory:")
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    sf = sessionmaker(bind=engine, expire_on_commit=False)
    user_repo = PostgresUserRepository(sf)
    user_repo.seed_default_users(settings)

    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_user_repository] = lambda: user_repo
    app.dependency_overrides[get_guideline_repository] = lambda: PostgresGuidelineRepository(sf)
    return TestClient(app)


def test_login_and_me_for_clinical_admin_and_staff() -> None:
    client = _client()

    # Invalid password -> 401
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@clinic.local", "password": "wrong"},
    )
    assert bad.status_code == 401
    assert bad.json()["status"] == "error"

    # Admin login -> signed Bearer token
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@clinic.local", "password": "Admin@1234"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    assert admin_login.json()["data"]["user"]["role"] == "clinical_admin"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "admin@clinic.local"

    # Tampered token -> 401
    tampered = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {admin_token}tampered"},
    )
    assert tampered.status_code == 401


def test_staff_bearer_token_blocked_from_admin_guideline_delete() -> None:
    client = _client()

    staff_login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@clinic.local", "password": "Staff@1234"},
    )
    assert staff_login.status_code == 200
    staff_token = staff_login.json()["data"]["access_token"]

    # Staff token cannot delete guidelines -> 403
    forbidden = client.delete(
        "/api/v1/guidelines/doc-1",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["status"] == "error"

    # Admin token passes RBAC -> reaches 404 for nonexistent doc
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@clinic.local", "password": "Admin@1234"},
    )
    admin_token = admin_login.json()["data"]["access_token"]
    allowed = client.delete(
        "/api/v1/guidelines/doc-1",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert allowed.status_code == 404
