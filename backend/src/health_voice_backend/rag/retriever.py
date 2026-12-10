"""Hybrid retriever combining BM25 keyword search + dense semantic similarity + RRF.

Why hybrid search?
- Keyword search (BM25) catches exact clinical acronyms, drug names, and dosage units
  (e.g., ORS, mg/kg, IMCI).
- Semantic search (cosine similarity on embeddings) catches paraphrases and noisy
  voice transcripts (e.g., "moderate dehydration" -> "some dehydration").
- Reciprocal Rank Fusion (RRF) merges both rankings cleanly using rank positions
  instead of mixing incompatible raw score scales.
"""

import re

import numpy as np
from rank_bm25 import BM25Okapi

from health_voice_backend.rag.models import GuidelineChunk, RetrievedChunk

_WORD_OR_NUMBER_RE = re.compile(r"[a-z0-9]+")

_ENGLISH_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "my",
        "of",
        "on",
        "or",
        "should",
        "that",
        "the",
        "this",
        "to",
        "used",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "with",
    }
)


def tokenize(text: str) -> list[str]:
    """Split text into lowercase clinical terms/numbers while dropping filler stopwords."""
    return [
        token
        for token in _WORD_OR_NUMBER_RE.findall(text.lower())
        if token not in _ENGLISH_STOPWORDS
    ]


def cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    """Compute cosine similarity (0..1 for aligned vectors) between two equal-length vectors."""
    if not vector_a or not vector_b or len(vector_a) != len(vector_b):
        return 0.0
    arr_a = np.asarray(vector_a, dtype=np.float32)
    arr_b = np.asarray(vector_b, dtype=np.float32)
    denominator = float(np.linalg.norm(arr_a) * np.linalg.norm(arr_b))
    if denominator == 0.0:
        return 0.0
    return float(np.dot(arr_a, arr_b) / denominator)


class HybridRetriever:
    """Ranks clinical guideline chunks using cached BM25 + vectorized semantic similarity."""

    def __init__(
        self,
        *,
        rrf_k: int = 60,
        min_dense_score: float = 0.25,
        min_bm25_score: float = 0.5,
    ) -> None:
        self._rrf_constant = rrf_k
        self._min_semantic_score = min_dense_score
        self._min_keyword_score = min_bm25_score

        # In-memory search caches — rebuilt automatically whenever guidelines change
        self._indexed_chunks_signature: tuple[tuple[str, int], ...] | None = None
        self._tokenized_chunks: list[list[str]] = []
        self._keyword_index: BM25Okapi | None = None
        self._normalized_embedding_matrix: np.ndarray | None = None
        self._embedding_dimension: int = 0

    def _refresh_index_if_chunks_changed(self, chunks: list[GuidelineChunk]) -> None:
        """Build and cache BM25 + unit-normalized embedding matrix once per corpus state."""
        signature = tuple((chunk.chunk_id, len(chunk.embedding)) for chunk in chunks)
        if signature == self._indexed_chunks_signature:
            return

        tokenized_chunks = [tokenize(f"{chunk.section} {chunk.text}") for chunk in chunks]
        keyword_index = BM25Okapi(tokenized_chunks) if any(tokenized_chunks) else None

        # Stack all chunk embeddings into one unit-length matrix so similarity is 1 dot product
        embedding_dims = {len(chunk.embedding) for chunk in chunks if chunk.embedding}
        if len(embedding_dims) == 1:
            dim = next(iter(embedding_dims))
            matrix = np.zeros((len(chunks), dim), dtype=np.float32)
            for idx, chunk in enumerate(chunks):
                if len(chunk.embedding) == dim:
                    vector = np.asarray(chunk.embedding, dtype=np.float32)
                    vector_length = float(np.linalg.norm(vector))
                    if vector_length > 0.0:
                        matrix[idx] = vector / vector_length
            self._normalized_embedding_matrix = matrix
            self._embedding_dimension = dim
        else:
            self._normalized_embedding_matrix = None
            self._embedding_dimension = 0

        self._tokenized_chunks = tokenized_chunks
        self._keyword_index = keyword_index
        self._indexed_chunks_signature = signature

    def _score_semantic_similarity(
        self,
        query_embedding: list[float],
        chunks: list[GuidelineChunk],
    ) -> list[float]:
        """Compute semantic cosine similarity between the query and every chunk."""
        if (
            self._normalized_embedding_matrix is not None
            and query_embedding
            and len(query_embedding) == self._embedding_dimension
        ):
            query_vector = np.asarray(query_embedding, dtype=np.float32)
            query_length = float(np.linalg.norm(query_vector))
            if query_length > 0.0:
                unit_query = query_vector / query_length
                return (self._normalized_embedding_matrix @ unit_query).tolist()
            return [0.0] * len(chunks)

        return [cosine_similarity(query_embedding, chunk.embedding) for chunk in chunks]

    def retrieve(
        self,
        *,
        query: str,
        query_embedding: list[float],
        chunks: list[GuidelineChunk],
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Return up to `top_k` relevant chunks ranked by hybrid BM25 + semantic RRF."""
        if not chunks or not query.strip():
            return []

        self._refresh_index_if_chunks_changed(chunks)
        query_tokens = tokenize(query)

        # 1. Keyword match scores (BM25)
        if query_tokens and self._keyword_index is not None:
            raw_keyword_scores = self._keyword_index.get_scores(query_tokens)
            keyword_scores = [float(score) for score in raw_keyword_scores]
        else:
            keyword_scores = [0.0] * len(chunks)

        # 2. Semantic meaning scores (cosine similarity)
        semantic_scores = self._score_semantic_similarity(query_embedding, chunks)

        # 3. Convert scores to 1-based rank positions for Reciprocal Rank Fusion
        keyword_sorted_indices = sorted(
            range(len(chunks)), key=lambda idx: keyword_scores[idx], reverse=True
        )
        semantic_sorted_indices = sorted(
            range(len(chunks)), key=lambda idx: semantic_scores[idx], reverse=True
        )
        keyword_rank_by_index = {
            idx: rank for rank, idx in enumerate(keyword_sorted_indices, start=1)
        }
        semantic_rank_by_index = {
            idx: rank for rank, idx in enumerate(semantic_sorted_indices, start=1)
        }

        # 4. Keep only chunks passing keyword OR semantic relevance, then fuse ranks with RRF
        unique_query_tokens = set(query_tokens)
        required_keyword_matches = 1 if len(unique_query_tokens) <= 1 else 2

        ranked_matches: list[RetrievedChunk] = []
        for idx, chunk in enumerate(chunks):
            keyword_score = keyword_scores[idx]
            semantic_score = semantic_scores[idx]
            matched_term_count = len(unique_query_tokens.intersection(self._tokenized_chunks[idx]))

            passes_keyword_threshold = (
                keyword_score >= self._min_keyword_score
                and matched_term_count >= required_keyword_matches
            )
            passes_semantic_threshold = semantic_score >= self._min_semantic_score
            if not (passes_keyword_threshold or passes_semantic_threshold):
                continue

            combined_rrf_score = 0.0
            if keyword_score > 0.0:
                combined_rrf_score += 1.0 / (self._rrf_constant + keyword_rank_by_index[idx])
            if semantic_score > 0.0:
                combined_rrf_score += 1.0 / (self._rrf_constant + semantic_rank_by_index[idx])

            ranked_matches.append(
                RetrievedChunk(
                    chunk=chunk,
                    rrf_score=combined_rrf_score,
                    bm25_score=keyword_score,
                    dense_score=semantic_score,
                )
            )

        ranked_matches.sort(key=lambda match: match.rrf_score, reverse=True)
        return ranked_matches[:top_k]
