import aio_pika
import orjson
from tenacity import retry, stop_after_attempt, wait_fixed

from app.core.config import Settings
from app.messaging.events import EventEnvelope


class RabbitBroker:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
    async def connect(self) -> aio_pika.abc.AbstractRobustConnection:
        return await aio_pika.connect_robust(self.settings.rabbitmq_url)

    async def declare_topology(
        self,
        channel: aio_pika.abc.AbstractChannel,
    ) -> aio_pika.abc.AbstractExchange:
        exchange = await channel.declare_exchange(
            self.settings.rabbitmq_exchange,
            aio_pika.ExchangeType.TOPIC,
            durable=True,
        )
        queue = await channel.declare_queue(self.settings.rabbitmq_ingest_queue, durable=True)
        await queue.bind(exchange, routing_key=self.settings.rabbitmq_ingest_routing_key)
        chat_queue = await channel.declare_queue(self.settings.rabbitmq_chat_queue, durable=True)
        await chat_queue.bind(exchange, routing_key=self.settings.rabbitmq_chat_routing_key)
        return exchange

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
    async def publish(self, event: EventEnvelope, routing_key: str) -> None:
        connection = await self.connect()
        async with connection:
            channel = await connection.channel()
            exchange = await self.declare_topology(channel)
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

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
    async def publish_reply(
        self,
        reply_to: str,
        correlation_id: str | None,
        event: EventEnvelope,
    ) -> None:
        connection = await self.connect()
        async with connection:
            channel = await connection.channel()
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
