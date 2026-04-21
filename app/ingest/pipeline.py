from typing import Any

from app.core.exceptions import BadRequestError
from app.retrieval.service import RetrievalService


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    normalized = " ".join(text.split())
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + chunk_size, len(normalized))
        chunks.append(normalized[start:end])
        if end == len(normalized):
            break
        start = max(end - overlap, 0)
    return chunks


class IngestPipeline:
    def __init__(self, retrieval: RetrievalService) -> None:
        self.retrieval = retrieval

    async def process(self, payload: dict[str, Any]) -> int:
        content = payload.get("content")
        if not content:
            raise BadRequestError(
                "Only direct text content ingestion is implemented in this scaffold."
            )

        chunks = chunk_text(content)
        metadata = {
            "source_uri": payload.get("source_uri"),
            "content_type": payload.get("content_type"),
            **payload.get("metadata", {}),
        }
        return await self.retrieval.index_document(
            document_id=str(payload["document_id"]),
            chunks=chunks,
            metadata=metadata,
        )
