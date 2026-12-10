"""Page- and section-aware clinical PDF parser and chunker using PyMuPDF.

Hardened for real-world clinical PDFs:
- Validates `%PDF-` magic bytes and max file size before parsing.
- Repairs Unicode ligatures, hyphenated line-wraps, and kerning-split letter runs.
- Produces strictly page-bounded chunks so every citation maps to `[Guideline, p. X]`.
"""

import re
import uuid

import pymupdf

from health_voice_backend.core.exceptions import GuidelineIngestionError
from health_voice_backend.rag.models import GuidelineChunk

_PDF_MAGIC_HEADER = b"%PDF-"
_NUMBERED_HEADING_RE = re.compile(r"^\d+(?:\.\d+)*\.?\s+[A-Z][^\n]{2,80}$")
_HYPHEN_BREAK_RE = re.compile(r"([A-Za-z]{2,})-\s*\n\s*([a-z]{2,})")
_KERNING_SPLIT_RE = re.compile(r"\b(?:[A-Za-z]\s){3,}[A-Za-z]\b")

_LIGATURES: dict[str, str] = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u00a0": " ",
}


def normalize_pdf_text(text: str) -> str:
    """Repair common PDF extraction artifacts (ligatures, hyphen breaks, kerning splits)."""
    cleaned = text
    for lig, replacement in _LIGATURES.items():
        if lig in cleaned:
            cleaned = cleaned.replace(lig, replacement)
    # Stitch hyphenated line-wraps (e.g., "dehy-\ndration" -> "dehydration")
    cleaned = _HYPHEN_BREAK_RE.sub(r"\1\2", cleaned)
    # Collapse kerning-split single-letter runs (e.g., "T R E A T M E N T" -> "TREATMENT")
    cleaned = _KERNING_SPLIT_RE.sub(lambda m: m.group(0).replace(" ", ""), cleaned)
    return cleaned


def validate_pdf_bytes(pdf_bytes: bytes, *, max_bytes: int) -> None:
    """Verify non-empty payload, size limit, and `%PDF-` magic-byte header."""
    if not pdf_bytes:
        raise GuidelineIngestionError("Uploaded PDF file is empty.")
    if len(pdf_bytes) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise GuidelineIngestionError(f"PDF exceeds maximum allowed size of {limit_mb} MB.")
    if not pdf_bytes.lstrip()[:5].startswith(_PDF_MAGIC_HEADER):
        raise GuidelineIngestionError(
            "Invalid PDF file: missing '%PDF-' magic-byte header."
        )


def _detect_heading(line: str) -> str | None:
    """Heuristically identify a clinical section heading line."""
    cleaned = line.strip()
    if not cleaned or len(cleaned) < 3 or len(cleaned) > 90:
        return None
    if cleaned.endswith((".", ";", ",")):
        return None
    if _NUMBERED_HEADING_RE.match(cleaned):
        return cleaned
    words = cleaned.split()
    if 1 <= len(words) <= 10 and cleaned.isupper() and any(ch.isalpha() for ch in cleaned):
        return cleaned.title()
    return None


class GuidelinePDFChunker:
    """Extracts text from clinical PDFs and creates page-bounded overlapping chunks."""

    def __init__(
        self,
        chunk_size_words: int = 180,
        chunk_overlap_words: int = 35,
        max_pdf_bytes: int = 25 * 1024 * 1024,
    ) -> None:
        if chunk_size_words <= 0:
            raise ValueError("chunk_size_words must be positive.")
        if chunk_overlap_words < 0 or chunk_overlap_words >= chunk_size_words:
            raise ValueError("chunk_overlap_words must be >= 0 and < chunk_size_words.")
        self._chunk_size = chunk_size_words
        self._chunk_overlap = chunk_overlap_words
        self._max_pdf_bytes = max_pdf_bytes

    def parse_pdf_bytes(
        self,
        pdf_bytes: bytes,
        guideline_title: str,
        document_id: str | None = None,
    ) -> tuple[str, int, list[GuidelineChunk]]:
        """Validate magic bytes, extract pages via PyMuPDF, normalize text, and chunk."""
        validate_pdf_bytes(pdf_bytes, max_bytes=self._max_pdf_bytes)

        try:
            doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            raise GuidelineIngestionError(f"Unable to open PDF document: {exc}") from exc

        try:
            pages: list[tuple[int, str]] = [
                (page_index + 1, normalize_pdf_text(page.get_text("text")))
                for page_index, page in enumerate(doc)
            ]
        finally:
            doc.close()

        doc_id = document_id or uuid.uuid4().hex[:12]
        chunks = self.chunk_pages(
            pages=pages,
            guideline_title=guideline_title.strip() or "Approved Clinical Guideline",
            document_id=doc_id,
        )
        if not chunks:
            raise GuidelineIngestionError(
                "No extractable text found in PDF. Ensure the guideline is text-searchable."
            )
        return doc_id, len(pages), chunks

    def chunk_pages(
        self,
        pages: list[tuple[int, str]],
        guideline_title: str,
        document_id: str,
    ) -> list[GuidelineChunk]:
        """Split `(page_number, text)` pairs into overlapping, page-bounded chunks."""
        chunks: list[GuidelineChunk] = []
        current_section = "General"
        step = self._chunk_size - self._chunk_overlap

        for page_number, raw_text in pages:
            lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
            if not lines:
                continue

            segments: list[tuple[str, list[str]]] = []
            buffer: list[str] = []
            for line in lines:
                heading = _detect_heading(line)
                if heading:
                    if buffer:
                        segments.append((current_section, buffer))
                        buffer = []
                    current_section = heading
                    buffer.append(heading)
                else:
                    buffer.append(line)
            if buffer:
                segments.append((current_section, buffer))

            chunk_index_on_page = 0
            for section_name, section_lines in segments:
                words = " ".join(section_lines).split()
                if not words:
                    continue
                for start in range(0, len(words), step):
                    window = words[start : start + self._chunk_size]
                    if not window:
                        break
                    chunk_index_on_page += 1
                    chunks.append(
                        GuidelineChunk(
                            chunk_id=f"{document_id}-p{page_number}-c{chunk_index_on_page}",
                            document_id=document_id,
                            guideline_title=guideline_title,
                            page_number=page_number,
                            section=section_name,
                            text=" ".join(window),
                        )
                    )
                    if start + self._chunk_size >= len(words):
                        break

        return chunks
