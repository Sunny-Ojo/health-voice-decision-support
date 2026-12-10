"""Hybrid retriever combining BM25 lexical search + Dense Vector similarity + RRF.

Why hybrid?
- BM25 catches exact clinical acronyms, drug names, and dosage units (e.g., ORS, mg/kg).
- Dense vector search catches semantic paraphrases and noisy voice transcripts.
- Reciprocal Rank Fusion (RRF) merges both rankings cleanly without fragile score scaling.
"""

import re

import numpy as np
from rank_bm25 import BM25Okapi

from health_voice_backend.rag.models import GuidelineChunk, RetrievedChunk

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS: frozenset[str] = frozenset(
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
    """Lowercase alphanumeric tokenizer preserving clinical terms while dropping stopwords."""
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length dense vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


class HybridRetriever:
    """Combines BM25 + vectorized dense cosine similarity via RRF with in-memory index cache."""

    def __init__(
        self,
        *,
        rrf_k: int = 60,
        min_dense_score: float = 0.25,
        min_bm25_score: float = 0.5,
    ) -> None:
        self._rrf_k = rrf_k
        self._min_dense_score = min_dense_score
        self._min_bm25_score = min_bm25_score
        self._cache_key: tuple[tuple[str, int], ...] | None = None
        self._cached_corpus_tokens: list[list[str]] = []
        self._cached_bm25: BM25Okapi | None = None
        self._cached_norm_matrix: np.ndarray | None = None
        self._cached_embed_dim: int = 0

    def _ensure_index(self, chunks: list[GuidelineChunk]) -> None:
        key = tuple((c.chunk_id, len(c.embedding)) for c in chunks)
        if key == self._cache_key:
            return

        corpus_tokens = [tokenize(f"{c.section} {c.text}") for c in chunks]
        bm25 = BM25Okapi(corpus_tokens) if any(corpus_tokens) else None

        # Pre-stack L2-normalized embedding matrix for single-shot BLAS dot product (<1ms)
        dims = {len(c.embedding) for c in chunks if c.embedding}
        if len(dims) == 1:
            dim = next(iter(dims))
            matrix = np.zeros((len(chunks), dim), dtype=np.float32)
            for idx, chunk in enumerate(chunks):
                if len(chunk.embedding) == dim:
                    vec = np.asarray(chunk.embedding, dtype=np.float32)
                    norm = float(np.linalg.norm(vec))
                    if norm > 0.0:
                        matrix[idx] = vec / norm
            self._cached_norm_matrix = matrix
            self._cached_embed_dim = dim
        else:
            self._cached_norm_matrix = None
            self._cached_embed_dim = 0

        self._cached_corpus_tokens = corpus_tokens
        self._cached_bm25 = bm25
        self._cache_key = key

    def retrieve(
        self,
        *,
        query: str,
        query_embedding: list[float],
        chunks: list[GuidelineChunk],
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Rank chunks using cached BM25 + vectorized dense similarity fused via RRF."""
        if not chunks or not query.strip():
            return []

        self._ensure_index(chunks)
        corpus_tokens = self._cached_corpus_tokens
        query_tokens = tokenize(query)

        # 1. BM25 lexical scores
        if query_tokens and self._cached_bm25 is not None:
            bm25_scores = [float(s) for s in self._cached_bm25.get_scores(query_tokens)]
        else:
            bm25_scores = [0.0] * len(chunks)

        # 2. Vectorized dense vector cosine similarity scores
        if (
            self._cached_norm_matrix is not None
            and query_embedding
            and len(query_embedding) == self._cached_embed_dim
        ):
            q_vec = np.asarray(query_embedding, dtype=np.float32)
            q_norm = float(np.linalg.norm(q_vec))
            if q_norm > 0.0:
                dense_scores = (self._cached_norm_matrix @ (q_vec / q_norm)).tolist()
            else:
                dense_scores = [0.0] * len(chunks)
        else:
            dense_scores = [cosine_similarity(query_embedding, c.embedding) for c in chunks]

        # 3. Compute 1-based ranks for each modality
        bm25_order = sorted(range(len(chunks)), key=lambda i: bm25_scores[i], reverse=True)
        dense_order = sorted(range(len(chunks)), key=lambda i: dense_scores[i], reverse=True)

        bm25_ranks = {idx: rank for rank, idx in enumerate(bm25_order, start=1)}
        dense_ranks = {idx: rank for rank, idx in enumerate(dense_order, start=1)}

        # 4. Fuse with RRF and filter out chunks below relevance thresholds
        query_token_set = set(query_tokens)
        min_lexical_matches = 1 if len(query_token_set) <= 1 else 2
        results: list[RetrievedChunk] = []
        for idx, chunk in enumerate(chunks):
            b_score = bm25_scores[idx]
            d_score = dense_scores[idx]
            lexical_matches = len(query_token_set.intersection(corpus_tokens[idx]))

            lexical_ok = b_score >= self._min_bm25_score and lexical_matches >= min_lexical_matches
            dense_ok = d_score >= self._min_dense_score
            if not (lexical_ok or dense_ok):
                continue

            rrf_score = 0.0
            if b_score > 0.0:
                rrf_score += 1.0 / (self._rrf_k + bm25_ranks[idx])
            if d_score > 0.0:
                rrf_score += 1.0 / (self._rrf_k + dense_ranks[idx])

            results.append(
                RetrievedChunk(
                    chunk=chunk,
                    rrf_score=rrf_score,
                    bm25_score=b_score,
                    dense_score=d_score,
                )
            )

        results.sort(key=lambda r: r.rrf_score, reverse=True)
        return results[:top_k]
