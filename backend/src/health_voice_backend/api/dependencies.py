"""FastAPI Dependency Injection wiring.

Routes and services receive abstractions via `Depends(...)` rather than
instantiating concrete providers or repositories directly (DIP + testability).
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from health_voice_backend.core.config import Settings, get_settings
from health_voice_backend.db.repositories import (
    PostgresGuidanceLogRepository,
    PostgresGuidelineRepository,
    PostgresUserRepository,
)
from health_voice_backend.db.session import get_session_factory
from health_voice_backend.providers.base import (
    ASRProvider,
    EmbeddingProvider,
    LLMProvider,
    TTSProvider,
)
from health_voice_backend.providers.factory import ProviderFactory
from health_voice_backend.rag.chunker import GuidelinePDFChunker
from health_voice_backend.rag.repository import GuidelineRepository
from health_voice_backend.rag.retriever import HybridRetriever
from health_voice_backend.rag.service import RAGService
from health_voice_backend.safety.detector import (
    RuleBasedClinicalSafetyDetector,
    SafetyDetector,
)
from health_voice_backend.safety.service import DecisionSupportService

SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_provider_factory(settings: SettingsDep) -> ProviderFactory:
    """Build a ProviderFactory from injected Settings."""
    return ProviderFactory(settings)


FactoryDep = Annotated[ProviderFactory, Depends(get_provider_factory)]


def get_llm_provider(factory: FactoryDep) -> LLMProvider:
    return factory.create_llm_provider()


def get_embedding_provider(factory: FactoryDep) -> EmbeddingProvider:
    return factory.create_embedding_provider()


def get_asr_provider(factory: FactoryDep) -> ASRProvider:
    return factory.create_asr_provider()


def get_tts_provider(factory: FactoryDep) -> TTSProvider:
    return factory.create_tts_provider()


@lru_cache(maxsize=4)
def _cached_guideline_repo(database_url: str) -> PostgresGuidelineRepository:
    return PostgresGuidelineRepository(get_session_factory(database_url))


@lru_cache(maxsize=4)
def _cached_retriever(
    rrf_k: int,
    min_dense_score: float,
    min_bm25_score: float,
) -> HybridRetriever:
    return HybridRetriever(
        rrf_k=rrf_k,
        min_dense_score=min_dense_score,
        min_bm25_score=min_bm25_score,
    )


def get_guideline_repository(settings: SettingsDep) -> GuidelineRepository:
    return _cached_guideline_repo(settings.database_url)


def get_user_repository(settings: SettingsDep) -> PostgresUserRepository:
    return PostgresUserRepository(get_session_factory(settings.database_url))


def get_guidance_log_repository(settings: SettingsDep) -> PostgresGuidanceLogRepository:
    return PostgresGuidanceLogRepository(get_session_factory(settings.database_url))


def get_pdf_chunker(settings: SettingsDep) -> GuidelinePDFChunker:
    return GuidelinePDFChunker(
        chunk_size_words=settings.rag_chunk_size_words,
        chunk_overlap_words=settings.rag_chunk_overlap_words,
        max_pdf_bytes=settings.max_pdf_upload_mb * 1024 * 1024,
    )


def get_hybrid_retriever(settings: SettingsDep) -> HybridRetriever:
    return _cached_retriever(
        rrf_k=settings.rag_rrf_k,
        min_dense_score=settings.rag_min_dense_score,
        min_bm25_score=settings.rag_min_bm25_score,
    )


def get_rag_service(
    settings: SettingsDep,
    repository: Annotated[GuidelineRepository, Depends(get_guideline_repository)],
    embedding_provider: Annotated[EmbeddingProvider, Depends(get_embedding_provider)],
    llm_provider: Annotated[LLMProvider, Depends(get_llm_provider)],
    retriever: Annotated[HybridRetriever, Depends(get_hybrid_retriever)],
    chunker: Annotated[GuidelinePDFChunker, Depends(get_pdf_chunker)],
) -> RAGService:
    return RAGService(
        repository=repository,
        embedding_provider=embedding_provider,
        llm_provider=llm_provider,
        retriever=retriever,
        chunker=chunker,
        default_top_k=settings.rag_top_k,
    )


RepositoryDep = Annotated[GuidelineRepository, Depends(get_guideline_repository)]
UserRepositoryDep = Annotated[PostgresUserRepository, Depends(get_user_repository)]
GuidanceLogDep = Annotated[PostgresGuidanceLogRepository, Depends(get_guidance_log_repository)]
RAGServiceDep = Annotated[RAGService, Depends(get_rag_service)]


def get_safety_detector() -> SafetyDetector:
    return RuleBasedClinicalSafetyDetector()


def get_decision_support_service(
    rag_service: RAGServiceDep,
    safety_detector: Annotated[SafetyDetector, Depends(get_safety_detector)],
) -> DecisionSupportService:
    return DecisionSupportService(
        rag_service=rag_service,
        safety_detector=safety_detector,
    )


DecisionSupportDep = Annotated[DecisionSupportService, Depends(get_decision_support_service)]
