import asyncio

import aio_pika
import orjson
import structlog
from tenacity import retry, stop_after_attempt, wait_fixed

from app.core.config import Settings
from app.messaging.events import EventEnvelope

logger = structlog.get_logger(__name__)


class RabbitBroker:
    """Long-lived RabbitMQ broker that reuses a single robust connection.

    `connect()` is idempotent and safe to call from any coroutine; the same
    `aio_pika.RobustConnection` is reused across publishes and consumers.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None
        self._lock = asyncio.Lock()

    @retry(stop=stop_after_attempt(5), wait=wait_fixed(1), reraise=True)
    async def _open_connection(self) -> aio_pika.abc.AbstractRobustConnection:
        return await aio_pika.connect_robust(
            self.settings.rabbitmq_url,
            heartbeat=30,
        )

    async def connect(self) -> aio_pika.abc.AbstractRobustConnection:
        if self._connection is not None and not self._connection.is_closed:
            return self._connection
        async with self._lock:
            if self._connection is None or self._connection.is_closed:
                logger.info("broker.connecting")
                self._connection = await self._open_connection()
                self._channel = None
                self._exchange = None
                logger.info("broker.connected")
        return self._connection

    async def channel(self) -> aio_pika.abc.AbstractChannel:
        connection = await self.connect()
        if self._channel is None or self._channel.is_closed:
            self._channel = await connection.channel()
            await self._channel.set_qos(prefetch_count=16)
            self._exchange = None
        return self._channel

    async def declare_topology(self) -> aio_pika.abc.AbstractExchange:
        channel = await self.channel()
        if self._exchange is not None:
            return self._exchange
        exchange = await channel.declare_exchange(
            self.settings.rabbitmq_exchange,
            aio_pika.ExchangeType.TOPIC,
            durable=True,
        )
        ingest_queue = await channel.declare_queue(
            self.settings.rabbitmq_ingest_queue, durable=True
        )
        await ingest_queue.bind(exchange, routing_key=self.settings.rabbitmq_ingest_routing_key)
        chat_queue = await channel.declare_queue(
            self.settings.rabbitmq_chat_queue, durable=True
        )
        await chat_queue.bind(exchange, routing_key=self.settings.rabbitmq_chat_routing_key)
        self._exchange = exchange
        return exchange

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1), reraise=True)
    async def publish(self, event: EventEnvelope, routing_key: str) -> None:
        exchange = await self.declare_topology()
        await exchange.publish(
            aio_pika.Message(
                body=orjson.dumps(event.model_dump()),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                content_type="application/json",
                message_id=event.event_id,
                correlation_id=event.correlation_id,
                type=event.event_type,
            ),
            routing_key=routing_key,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1), reraise=True)
    async def publish_reply(
        self,
        reply_to: str,
        correlation_id: str | None,
        event: EventEnvelope,
    ) -> None:
        channel = await self.channel()
        await channel.default_exchange.publish(
            aio_pika.Message(
                body=orjson.dumps(event.model_dump()),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                content_type="application/json",
                message_id=event.event_id,
                correlation_id=correlation_id,
                type=event.event_type,
            ),
            routing_key=reply_to,
        )

    async def close(self) -> None:
        if self._connection is not None and not self._connection.is_closed:
            logger.info("broker.closing")
            await self._connection.close()
        self._connection = None
        self._channel = None
        self._exchange = None
