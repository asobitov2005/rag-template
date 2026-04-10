from pydantic import BaseModel, Field


class SearchToolInput(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


TOOL_REGISTRY = {
    "search_documents": SearchToolInput,
}
