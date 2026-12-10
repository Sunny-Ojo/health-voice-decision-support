"""Unit tests for Phase 2: PyMuPDF chunker, Repository, Hybrid RRF Retriever, and RAGService."""

import pymupdf
import pytest
from sqlalchemy.orm import sessionmaker

from health_voice_backend.core.exceptions import GuidelineIngestionError
from health_voice_backend.db.models import Base
from health_voice_backend.db.repositories import PostgresGuidelineRepository
from health_voice_backend.db.session import build_engine
from health_voice_backend.providers.base import EmbeddingProvider, LLMProvider, LLMResponse
from health_voice_backend.rag.chunker import GuidelinePDFChunker
from health_voice_backend.rag.models import GuidelineChunk
from health_voice_backend.rag.repository import InMemoryGuidelineRepository
from health_voice_backend.rag.retriever import HybridRetriever
from health_voice_backend.rag.service import RAGService


def _make_sample_pdf_bytes() -> bytes:
    """Create a real two-page clinical guideline PDF in memory using PyMuPDF."""
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text(
        (72, 72),
        "1.1 Oral Rehydration Therapy\n"
        "For children with moderate dehydration, give ORS 75 ml/kg over 4 hours.\n"
        "Reassess hydration status after 4 hours.",
    )
    page2 = doc.new_page()
    page2.insert_text(
        (72, 72),
        "1.2 Uncomplicated Malaria\n"
        "First-line treatment is artemether-lumefantrine given twice daily for 3 days.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class _FakeEmbeddingProvider(EmbeddingProvider):
    """Deterministic keyword-mapped embeddings for fast unit tests."""

    @property
    def provider_name(self) -> str:
        return "fake-emb"

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            lower = text.lower()
            vectors.append(
                [
                    1.0 if ("ors" in lower or "dehydration" in lower) else 0.0,
                    1.0 if ("malaria" in lower or "artemether" in lower) else 0.0,
                    1.0 if ("pneumonia" in lower or "amoxicillin" in lower) else 0.0,
                ]
            )
        return vectors


class _FakeLLMProvider(LLMProvider):
    def __init__(self, reply: str) -> None:
        self._reply = reply
        self.call_count = 0

    @property
    def provider_name(self) -> str:
        return "fake-llm"

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> LLMResponse:
        self.call_count += 1
        return LLMResponse(text=self._reply, model="fake-model", provider=self.provider_name)


def test_chunker_extracts_pages_and_sections_from_real_pdf() -> None:
    chunker = GuidelinePDFChunker(chunk_size_words=100, chunk_overlap_words=20)
    doc_id, pages_count, chunks = chunker.parse_pdf_bytes(
        pdf_bytes=_make_sample_pdf_bytes(),
        guideline_title="WHO IMCI",
    )

    assert doc_id
    assert pages_count == 2
    assert len(chunks) == 2
    assert chunks[0].page_number == 1
    assert chunks[0].section == "1.1 Oral Rehydration Therapy"
    assert "ORS 75 ml/kg" in chunks[0].text
    assert chunks[1].page_number == 2
    assert chunks[1].section == "1.2 Uncomplicated Malaria"


def test_chunker_rejects_empty_or_invalid_pdf() -> None:
    chunker = GuidelinePDFChunker()
    with pytest.raises(GuidelineIngestionError):
        chunker.parse_pdf_bytes(pdf_bytes=b"", guideline_title="Empty")
    with pytest.raises(GuidelineIngestionError):
        chunker.parse_pdf_bytes(pdf_bytes=b"not-a-pdf", guideline_title="Broken")


def test_postgres_guideline_repository_persists_upserts_and_deletes() -> None:
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    repo = PostgresGuidelineRepository(sessionmaker(bind=engine, expire_on_commit=False))

    chunk_v1 = GuidelineChunk(
        chunk_id="doc1-p1-c1",
        document_id="doc1",
        guideline_title="WHO IMCI",
        page_number=1,
        section="Dehydration",
        text="Give ORS 75 ml/kg.",
        embedding=[1.0, 0.0, 0.0],
    )
    repo.save_chunks([chunk_v1])
    assert len(repo.list_chunks()) == 1
    summaries = repo.list_documents()
    assert len(summaries) == 1
    assert summaries[0].guideline_title == "WHO IMCI"
    assert summaries[0].page_count == 1

    # Delete removes chunks cleanly
    assert repo.delete_document("doc1") == 1
    assert repo.list_chunks() == []


def test_hybrid_retriever_ranks_relevant_chunk_and_filters_out_of_scope() -> None:
    retriever = HybridRetriever(rrf_k=60, min_dense_score=0.25, min_bm25_score=0.5)
    chunks = [
        GuidelineChunk(
            chunk_id="c1",
            document_id="d1",
            guideline_title="WHO IMCI",
            page_number=1,
            section="Dehydration",
            text="Give ORS 75 ml/kg over 4 hours for moderate dehydration.",
            embedding=[1.0, 0.0, 0.0],
        ),
        GuidelineChunk(
            chunk_id="c2",
            document_id="d1",
            guideline_title="WHO IMCI",
            page_number=2,
            section="Malaria",
            text="Treat uncomplicated malaria with artemether-lumefantrine.",
            embedding=[0.0, 1.0, 0.0],
        ),
    ]

    hits = retriever.retrieve(
        query="What is the ORS dose for dehydration?",
        query_embedding=[1.0, 0.0, 0.0],
        chunks=chunks,
        top_k=2,
    )
    assert len(hits) >= 1
    assert hits[0].chunk.chunk_id == "c1"

    # Out-of-scope query returns no hits
    unrelated = retriever.retrieve(
        query="How do I configure a Wi-Fi router?",
        query_embedding=[0.0, 0.0, 0.0],
        chunks=chunks,
        top_k=2,
    )
    assert unrelated == []


async def test_rag_service_returns_cited_answer_and_refuses_out_of_scope() -> None:
    repo = InMemoryGuidelineRepository()
    llm = _FakeLLMProvider("Give ORS 75 ml/kg over 4 hours [WHO IMCI, p. 1].")
    service = RAGService(
        repository=repo,
        embedding_provider=_FakeEmbeddingProvider(),
        llm_provider=llm,
        retriever=HybridRetriever(),
        chunker=GuidelinePDFChunker(),
    )

    ingest = await service.ingest_pdf(
        pdf_bytes=_make_sample_pdf_bytes(),
        guideline_title="WHO IMCI",
    )
    assert ingest.pages_processed == 2
    assert ingest.chunks_created == 2

    # In-scope clinical query -> grounded answer with clickable citation
    answer = await service.answer_question("What is the ORS dosage for moderate dehydration?")
    assert answer.grounded is True
    assert answer.refused is False
    assert "[WHO IMCI, p. 1]" in answer.answer
    assert any(c.label == "[WHO IMCI, p. 1]" for c in answer.citations)
    assert llm.call_count == 1

    # Out-of-scope query -> deterministic refusal without calling the LLM
    refusal = await service.answer_question("What is the chemotherapy dose for stage 4 glioma?")
    assert refusal.grounded is False
    assert refusal.refused is True
    assert refusal.citations == []
    assert llm.call_count == 1


async def test_rag_service_converts_llm_sentinel_into_structured_refusal() -> None:
    repo = InMemoryGuidelineRepository()
    llm = _FakeLLMProvider("INSUFFICIENT_GUIDELINE_EVIDENCE")
    service = RAGService(
        repository=repo,
        embedding_provider=_FakeEmbeddingProvider(),
        llm_provider=llm,
        retriever=HybridRetriever(),
        chunker=GuidelinePDFChunker(),
    )
    await service.ingest_pdf(pdf_bytes=_make_sample_pdf_bytes(), guideline_title="WHO IMCI")

    answer = await service.answer_question("What is the IV ORS dose for neonates?")
    assert answer.grounded is False
    assert answer.refused is True
    assert answer.citations == []
