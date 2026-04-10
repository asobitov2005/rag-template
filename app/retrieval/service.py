from typing import Any

from app.core.config import Settings
from app.retrieval.embeddings import build_embedding_service
from app.retrieval.qdrant_store import QdrantStore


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
        try:
            query_vector = await self.embedder.embed_query(query)
            return await self.store.search(query_vector, limit=limit)
        except Exception:
            return []

    async def index_document(
        self,
        document_id: str,
        chunks: list[str],
        metadata: dict[str, Any],
    ) -> int:
        vectors = await self.embedder.embed_documents(chunks)
        return await self.store.upsert(
            document_id=document_id,
            texts=chunks,
            vectors=vectors,
            metadata=metadata,
        )
