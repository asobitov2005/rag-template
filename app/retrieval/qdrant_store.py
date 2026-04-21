from typing import Any
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import AsyncQdrantClient, models


class QdrantStore:
    def __init__(self, url: str, collection_name: str) -> None:
        self.client = AsyncQdrantClient(url=url)
        self.collection_name = collection_name

    async def ensure_collection(self, vector_size: int) -> None:
        exists = await self.client.collection_exists(self.collection_name)
        if exists:
            return

        await self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=vector_size,
                distance=models.Distance.COSINE,
            ),
        )

    async def upsert(
        self,
        document_id: str,
        texts: list[str],
        vectors: list[list[float]],
        metadata: dict[str, Any],
    ) -> int:
        if not vectors:
            return 0

        await self.ensure_collection(vector_size=len(vectors[0]))
        points = [
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, f"{document_id}:{index}")),
                vector=vector,
                payload={
                    "document_id": document_id,
                    "chunk_index": index,
                    "text": text,
                    **metadata,
                },
            )
            for index, (text, vector) in enumerate(zip(texts, vectors, strict=True))
        ]
        await self.client.upsert(collection_name=self.collection_name, points=points, wait=True)
        return len(points)

    async def search(self, vector: list[float], limit: int) -> list[str]:
        exists = await self.client.collection_exists(self.collection_name)
        if not exists:
            return []

        response = await self.client.query_points(
            collection_name=self.collection_name,
            query=vector,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        return [
            str(point.payload.get("text", ""))
            for point in response.points
            if point.payload and point.payload.get("text")
        ]
