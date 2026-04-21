from pydantic import BaseModel, Field, model_validator


class IngestRequest(BaseModel):
    document_id: str = Field(min_length=1, max_length=256)
    source_uri: str | None = Field(default=None, min_length=1, max_length=2048)
    content: str | None = Field(default=None, min_length=1)
    content_type: str = Field(default="application/pdf", min_length=1, max_length=255)
    metadata: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_source(self) -> "IngestRequest":
        if not self.content:
            raise ValueError(
                "This scaffold currently requires `content`; "
                "source_uri-only ingestion is not implemented."
            )
        return self


class IngestResponse(BaseModel):
    status: str
    document_id: str
    queue: str
    event_id: str
