from pydantic import BaseModel, Field

from app.privacy import redact_pii


class PolicyDocument(BaseModel):
    doc_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=250)
    source_code: str = Field(min_length=1, max_length=64)
    version: str = Field(default="1.0", max_length=32)
    content: str = Field(min_length=1)


class DocumentChunk(BaseModel):
    chunk_id: str
    doc_id: str
    chunk_index: int
    content: str
    char_start: int
    char_end: int
    metadata: dict[str, str]


def chunk_document(
    doc: PolicyDocument,
    max_chars: int = 800,
    overlap: int = 120,
) -> tuple[list[DocumentChunk], dict[str, int]]:
    """Redact PII first, then split document into overlapping chunks."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be >= 0 and smaller than max_chars")

    redacted = redact_pii(doc.content)
    text = redacted.text.strip()
    if not text:
        return [], redacted.redactions

    chunks: list[DocumentChunk] = []
    start = 0
    index = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + max_chars, text_len)
        if end < text_len:
            split_at = text.rfind("\n\n", start, end)
            if split_at <= start:
                split_at = text.rfind(". ", start, end)
                if split_at > start:
                    split_at += 1
            if split_at <= start:
                split_at = text.rfind(" ", start, end)
            if split_at > start:
                end = split_at

        piece = text[start:end].strip()
        if piece:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc.doc_id}#chunk-{index}",
                    doc_id=doc.doc_id,
                    chunk_index=index,
                    content=piece,
                    char_start=start,
                    char_end=end,
                    metadata={
                        "title": doc.title,
                        "source_code": doc.source_code,
                        "version": doc.version,
                    },
                )
            )
            index += 1

        if end >= text_len:
            break
        next_start = max(end - overlap, start + 1)
        start = next_start

    return chunks, redacted.redactions
