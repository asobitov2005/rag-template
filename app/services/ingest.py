from app.core.config import Settings
from app.messaging.broker import RabbitBroker
from app.messaging.events import build_event
from app.schemas.ingest import IngestRequest, IngestResponse


class IngestService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.broker = RabbitBroker(settings)

    async def enqueue(self, payload: IngestRequest) -> IngestResponse:
        event = build_event(
            event_type=self.settings.rabbitmq_ingest_routing_key,
            payload=payload.model_dump(),
            source="api",
            correlation_id=payload.document_id,
        )
        await self.broker.publish(event, routing_key=self.settings.rabbitmq_ingest_routing_key)

        return IngestResponse(
            status="queued",
            document_id=payload.document_id,
            queue=self.settings.rabbitmq_ingest_queue,
            event_id=event.event_id,
        )
