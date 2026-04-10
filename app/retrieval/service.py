from typing import Any

import structlog

from app.core.config import Settings
from app.retrieval.embeddings import build_embedding_service
from app.retrieval.qdrant_store import QdrantStore

logger = structlog.get_logger(__name__)


class RetrievalService:
    def __init__(self, settings: Settings) -> None:
        self.default_top_k = settings.default_top_k
        self.embedder = build_embedding_service(settings)
        self.store = QdrantStore(
            url=settings.qdrant_url,
            collection_name=settings.qdrant_collection,
        )

    async def search(self, query: str, top_k: int | None = None) -> list[str]:
        limit = top_k or self.default_top_k
        logger.info("retrieval.search.start", limit=limit, query_length=len(query))
        query_vector = await self.embedder.embed_query(query)
        results = await self.store.search(query_vector, limit=limit)
        logger.info("retrieval.search.completed", limit=limit, hits=len(results))
        return results

    async def index_document(
        self,
        document_id: str,
        chunks: list[str],
        metadata: dict[str, Any],
    ) -> int:
        logger.info(
            "retrieval.index.start",
            document_id=document_id,
            chunk_count=len(chunks),
        )
        vectors = await self.embedder.embed_documents(chunks)
        indexed = await self.store.upsert(
            document_id=document_id,
            texts=chunks,
            vectors=vectors,
            metadata=metadata,
        )
        logger.info(
            "retrieval.index.completed",
            document_id=document_id,
            indexed=indexed,
        )
        return indexed
