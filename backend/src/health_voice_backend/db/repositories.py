"""PostgreSQL repositories (Repository Pattern + Dependency Inversion).

Replaces local JSON file storage completely with PostgreSQL-backed persistence
via SQLAlchemy 2.0, while keeping an in-memory chunk cache invalidated on write
so hybrid retrieval stays sub-2ms.
"""

import hashlib
import hmac
import secrets
from typing import cast

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from health_voice_backend.core.auth import AuthenticatedUser, UserRole
from health_voice_backend.core.config import Settings
from health_voice_backend.core.exceptions import AuthenticationError
from health_voice_backend.db.models import (
    GuidanceLogRecord,
    GuidelineChunkRecord,
    UserRecord,
)
from health_voice_backend.rag.models import GuidelineChunk
from health_voice_backend.rag.repository import GuidelineRepository
from health_voice_backend.safety.models import DecisionSupportResponse

_PBKDF2_ITERATIONS = 120_000


def hash_password(password: str, *, salt: str | None = None) -> str:
    """Create a salted PBKDF2-HMAC-SHA256 password hash."""
    resolved_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        resolved_salt.encode("ascii"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${resolved_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    iterations = int(parts[1])
    salt = parts[2]
    expected_digest = parts[3]
    computed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("ascii"),
        iterations,
    ).hex()
    return hmac.compare_digest(computed, expected_digest)


class PostgresGuidelineRepository(GuidelineRepository):
    """PostgreSQL-backed GuidelineRepository with write-invalidated memory cache."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._cached_chunks: list[GuidelineChunk] | None = None

    def save_chunks(self, chunks: list[GuidelineChunk]) -> None:
        if not chunks:
            return
        incoming_doc_ids = list({c.document_id for c in chunks})
        with self._session_factory() as session:
            session.execute(
                delete(GuidelineChunkRecord).where(
                    GuidelineChunkRecord.document_id.in_(incoming_doc_ids)
                )
            )
            session.add_all(
                [
                    GuidelineChunkRecord(
                        chunk_id=c.chunk_id,
                        document_id=c.document_id,
                        guideline_title=c.guideline_title,
                        page_number=c.page_number,
                        section=c.section,
                        text=c.text,
                        embedding=list(c.embedding),
                    )
                    for c in chunks
                ]
            )
            session.commit()
        self._cached_chunks = None

    def list_chunks(self) -> list[GuidelineChunk]:
        if self._cached_chunks is not None:
            return list(self._cached_chunks)
        with self._session_factory() as session:
            rows = session.scalars(select(GuidelineChunkRecord)).all()
            chunks = [
                GuidelineChunk(
                    chunk_id=r.chunk_id,
                    document_id=r.document_id,
                    guideline_title=r.guideline_title,
                    page_number=r.page_number,
                    section=r.section,
                    text=r.text,
                    embedding=list(r.embedding),
                )
                for r in rows
            ]
        self._cached_chunks = chunks
        return list(chunks)

    def delete_document(self, document_id: str) -> int:
        with self._session_factory() as session:
            result = session.execute(
                delete(GuidelineChunkRecord).where(
                    GuidelineChunkRecord.document_id == document_id
                )
            )
            session.commit()
            removed = int(result.rowcount or 0)
        if removed > 0:
            self._cached_chunks = None
        return removed

    def clear(self) -> None:
        with self._session_factory() as session:
            session.execute(delete(GuidelineChunkRecord))
            session.commit()
        self._cached_chunks = []


class PostgresUserRepository:
    """PostgreSQL-backed user authentication and seeding repository."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def seed_default_users(self, settings: Settings) -> None:
        """Idempotently seed default clinical_admin and health_worker accounts."""
        defaults: tuple[tuple[str, str, str, UserRole], ...] = (
            (
                settings.default_admin_email.strip().lower(),
                "Dr. Amara Okafor",
                settings.default_admin_password.get_secret_value(),
                "clinical_admin",
            ),
            (
                settings.default_staff_email.strip().lower(),
                "Nurse Chidi Eze",
                settings.default_staff_password.get_secret_value(),
                "health_worker",
            ),
        )
        with self._session_factory() as session:
            for email, full_name, password, role in defaults:
                existing = session.scalar(select(UserRecord).where(UserRecord.email == email))
                if existing is None:
                    session.add(
                        UserRecord(
                            email=email,
                            full_name=full_name,
                            role=role,
                            password_hash=hash_password(password),
                            is_active=True,
                        )
                    )
            session.commit()

    def authenticate(self, *, email: str, password: str) -> AuthenticatedUser:
        """Verify credentials against PostgreSQL `users` table."""
        normalized = email.strip().lower()
        with self._session_factory() as session:
            record = session.scalar(
                select(UserRecord).where(
                    UserRecord.email == normalized,
                    UserRecord.is_active.is_(True),
                )
            )
            if record is None or not verify_password(password, record.password_hash):
                raise AuthenticationError("Invalid clinic email or password.")
            return AuthenticatedUser(
                email=record.email,
                full_name=record.full_name,
                role=cast(UserRole, record.role),
            )


class PostgresGuidanceLogRepository:
    """PostgreSQL-backed audit log for clinical guidance queries."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def log_interaction(
        self,
        *,
        response: DecisionSupportResponse,
        user_email: str | None = None,
    ) -> None:
        with self._session_factory() as session:
            session.add(
                GuidanceLogRecord(
                    user_email=user_email,
                    question=response.question,
                    answer=response.answer,
                    citations=[c.model_dump() for c in response.citations],
                    grounded=response.grounded,
                    refused=response.refused,
                    escalation_level=response.safety.level,
                    matched_triggers=list(response.safety.matched_triggers),
                    provider=response.provider,
                    model=response.model,
                )
            )
            session.commit()

    def list_recent(self, *, limit: int = 25) -> list[dict[str, object]]:
        with self._session_factory() as session:
            rows = session.scalars(
                select(GuidanceLogRecord)
                .order_by(GuidanceLogRecord.created_at.desc(), GuidanceLogRecord.id.desc())
                .limit(limit)
            ).all()
            return [
                {
                    "id": r.id,
                    "user_email": r.user_email,
                    "question": r.question,
                    "answer": r.answer,
                    "citations": r.citations,
                    "grounded": r.grounded,
                    "refused": r.refused,
                    "escalation_level": r.escalation_level,
                    "matched_triggers": r.matched_triggers,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
