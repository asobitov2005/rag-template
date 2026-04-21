import asyncio
import signal

import aio_pika
import orjson
import structlog

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.graph.builder import build_chat_graph
from app.ingest.pipeline import IngestPipeline
from app.messaging.broker import RabbitBroker
from app.messaging.events import EventEnvelope, build_event
from app.observability.langsmith import configure_langsmith
from app.providers.factory import build_provider
from app.retrieval.service import RetrievalService
from app.schemas.chat import ChatRequest
from app.services.chat import ChatService
from app.services.session import SessionService

logger = structlog.get_logger(__name__)


async def _republish_with_retry(
    broker: RabbitBroker,
    message: EventEnvelope,
    routing_key: str,
    retry_count: int,
) -> None:
    retry_event = build_event(
        event_type=message.event_type,
        payload={**message.payload, "_retry_count": retry_count + 1},
        source=message.source,
        correlation_id=message.correlation_id,
    )
    await broker.publish(retry_event, routing_key=routing_key)


async def consume() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    configure_langsmith(settings)

    broker = RabbitBroker(settings)
    retrieval = RetrievalService(settings)
    pipeline = IngestPipeline(retrieval)
    provider = build_provider(settings)
    sessions = SessionService(
        ttl_minutes=settings.session_ttl_minutes,
        max_messages=settings.session_max_messages,
        backend=settings.session_backend,
        postgres_url=settings.session_postgres_url,
        postgres_min_pool_size=settings.session_pg_min_pool_size,
        postgres_max_pool_size=settings.session_pg_max_pool_size,
        cleanup_interval_seconds=settings.session_cleanup_interval_seconds,
    )
    await sessions.initialize()
    chat_graph = build_chat_graph(provider=provider, retrieval=retrieval)
    chat_service = ChatService(
        provider=provider,
        retrieval=retrieval,
        graph=chat_graph,
        sessions=sessions,
    )

    await broker.declare_topology()
    channel = await broker.channel()
    ingest_queue = await channel.declare_queue(settings.rabbitmq_ingest_queue, durable=True)
    chat_queue = await channel.declare_queue(settings.rabbitmq_chat_queue, durable=True)

    logger.info(
        "worker.started",
        ingest_queue=settings.rabbitmq_ingest_queue,
        chat_queue=settings.rabbitmq_chat_queue,
    )

    async def on_ingest(message: aio_pika.abc.AbstractIncomingMessage) -> None:
        async with message.process(requeue=True):
            raw_event = orjson.loads(message.body)
            event = EventEnvelope.model_validate(raw_event)
            retry_count = int(event.payload.get("_retry_count", 0))
            logger.info(
                "worker.ingest.received",
                event_type=event.event_type,
                event_id=event.event_id,
                retry_count=retry_count,
            )
            try:
                chunk_count = await pipeline.process(event.payload)
                completed = build_event(
                    event_type="document.indexed",
                    payload={
                        "document_id": event.payload["document_id"],
                        "chunk_count": chunk_count,
                    },
                    source="worker",
                    correlation_id=event.correlation_id or event.payload["document_id"],
                )
                await broker.publish(completed, routing_key="document.indexed")
                logger.info(
                    "worker.ingest.completed",
                    document_id=event.payload["document_id"],
                    chunk_count=chunk_count,
                )
            except Exception as exc:
                if retry_count < settings.worker_max_retries:
                    await _republish_with_retry(
                        broker=broker,
                        message=event,
                        routing_key=settings.rabbitmq_ingest_routing_key,
                        retry_count=retry_count,
                    )
                    logger.warning(
                        "worker.ingest.retry_scheduled",
                        document_id=event.payload.get("document_id"),
                        retry_count=retry_count + 1,
                        error=str(exc),
                    )
                    return

                failed = build_event(
                    event_type="document.failed",
                    payload={
                        "document_id": event.payload.get("document_id"),
                        "error": str(exc),
                    },
                    source="worker",
                    correlation_id=event.correlation_id or str(event.payload.get("document_id")),
                )
                await broker.publish(failed, routing_key="document.failed")
                logger.exception(
                    "worker.ingest.failed",
                    document_id=event.payload.get("document_id"),
                )

    async def on_chat(message: aio_pika.abc.AbstractIncomingMessage) -> None:
        async with message.process(requeue=True):
            raw_event = orjson.loads(message.body)
            event = EventEnvelope.model_validate(raw_event)
            retry_count = int(event.payload.get("_retry_count", 0))
            logger.info(
                "worker.chat.received",
                event_type=event.event_type,
                event_id=event.event_id,
                retry_count=retry_count,
            )
            try:
                payload = ChatRequest.model_validate(event.payload)
                response = await chat_service.run(payload)
                completed = build_event(
                    event_type="chat.completed",
                    payload=response.model_dump(),
                    source="worker",
                    correlation_id=event.correlation_id,
                )
                if message.reply_to:
                    await broker.publish_reply(
                        reply_to=message.reply_to,
                        correlation_id=message.correlation_id,
                        event=completed,
                    )
                else:
                    await broker.publish(completed, routing_key="chat.completed")
                logger.info("worker.chat.completed", correlation_id=event.correlation_id)
            except Exception as exc:
                if retry_count < settings.worker_max_retries:
                    await _republish_with_retry(
                        broker=broker,
                        message=event,
                        routing_key=settings.rabbitmq_chat_routing_key,
                        retry_count=retry_count,
                    )
                    logger.warning(
                        "worker.chat.retry_scheduled",
                        correlation_id=event.correlation_id,
                        retry_count=retry_count + 1,
                        error=str(exc),
                    )
                    return

                failed = build_event(
                    event_type="chat.failed",
                    payload={"error": str(exc)},
                    source="worker",
                    correlation_id=event.correlation_id,
                )
                if message.reply_to:
                    await broker.publish_reply(
                        reply_to=message.reply_to,
                        correlation_id=message.correlation_id,
                        event=failed,
                    )
                else:
                    await broker.publish(failed, routing_key="chat.failed")
                logger.exception("worker.chat.failed", correlation_id=event.correlation_id)

    await ingest_queue.consume(on_ingest)
    await chat_queue.consume(on_chat)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    def _request_shutdown() -> None:
        logger.info("worker.shutdown.requested")
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_shutdown)
        except NotImplementedError:
            # Signal handlers are not available on some platforms (e.g. Windows).
            signal.signal(sig, lambda *_: _request_shutdown())

    try:
        await stop_event.wait()
    finally:
        logger.info("worker.stopping")
        await sessions.close()
        await broker.close()
        logger.info("worker.stopped")


def run_worker() -> None:
    asyncio.run(consume())
