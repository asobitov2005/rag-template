from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class EventEnvelope(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    source: str
    occurred_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    correlation_id: str | None = None
    payload: dict[str, Any]


def build_event(
    event_type: str,
    payload: dict[str, Any],
    source: str,
    correlation_id: str | None = None,
) -> EventEnvelope:
    return EventEnvelope(
        event_type=event_type,
        source=source,
        correlation_id=correlation_id,
        payload=payload,
    )
