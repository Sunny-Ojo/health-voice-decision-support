"""Guideline Repository abstraction (Repository Pattern).

Decouples persistence from RAG/retrieval logic so PostgreSQL is the production
backing store (`db/repositories.py`) while tests can inject `InMemoryGuidelineRepository`
with zero changes to HybridRetriever or RAGService (DIP + OCP).
"""

from abc import ABC, abstractmethod
from collections import defaultdict

from health_voice_backend.rag.models import GuidelineChunk, GuidelineDocumentSummary


class GuidelineRepository(ABC):
    """Abstract repository for storing and querying approved clinical guideline chunks."""

    @abstractmethod
    def save_chunks(self, chunks: list[GuidelineChunk]) -> None:
        """Persist new chunks (replacing any existing chunks with the same document_id)."""

    @abstractmethod
    def list_chunks(self) -> list[GuidelineChunk]:
        """Return all stored guideline chunks."""

    @abstractmethod
    def delete_document(self, document_id: str) -> int:
        """Delete all chunks belonging to document_id; return number of removed chunks."""

    @abstractmethod
    def clear(self) -> None:
        """Remove all stored chunks."""

    def list_documents(self) -> list[GuidelineDocumentSummary]:
        """Aggregate document-level summaries from stored chunks (DRY)."""
        by_doc: dict[str, list[GuidelineChunk]] = defaultdict(list)
        for chunk in self.list_chunks():
            by_doc[chunk.document_id].append(chunk)

        summaries: list[GuidelineDocumentSummary] = []
        for doc_id, doc_chunks in sorted(by_doc.items()):
            pages = {c.page_number for c in doc_chunks}
            summaries.append(
                GuidelineDocumentSummary(
                    document_id=doc_id,
                    guideline_title=doc_chunks[0].guideline_title,
                    chunk_count=len(doc_chunks),
                    page_count=len(pages),
                )
            )
        return summaries


class InMemoryGuidelineRepository(GuidelineRepository):
    """In-memory repository ideal for fast, isolated unit tests."""

    def __init__(self) -> None:
        self._chunks: list[GuidelineChunk] = []

    def save_chunks(self, chunks: list[GuidelineChunk]) -> None:
        if not chunks:
            return
        incoming_doc_ids = {c.document_id for c in chunks}
        self._chunks = [c for c in self._chunks if c.document_id not in incoming_doc_ids]
        self._chunks.extend(chunks)

    def list_chunks(self) -> list[GuidelineChunk]:
        return list(self._chunks)

    def delete_document(self, document_id: str) -> int:
        before = len(self._chunks)
        self._chunks = [c for c in self._chunks if c.document_id != document_id]
        return before - len(self._chunks)

    def clear(self) -> None:
        self._chunks.clear()
