import logging

from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika.abc import AbstractChannel, AbstractRobustConnection, AbstractExchange

from app.messaging.events import (
    OrderAssignedEvent,
    OrderCreatedEvent,
    OrderDeliveredEvent,
    OrderPickedUpEvent,
)


Event = (
    OrderCreatedEvent
    | OrderAssignedEvent
    | OrderPickedUpEvent
    | OrderDeliveredEvent
)

logger = logging.getLogger(__name__)


class RabbitMQPublisher:
    def __init__(
        self,
        connection: AbstractRobustConnection,
        exchange_name: str = "quickbite.events",
    ) -> None:
        self._connection = connection
        self._exchange_name = exchange_name
        self._channel: AbstractChannel | None = None
        self._exchange: AbstractExchange | None = None

    async def initialize(self) -> None:
        self._channel = await self._connection.channel(
            publisher_confirms=True,
            on_return_raises=True,
        )
        self._exchange = await self._channel.declare_exchange(
            self._exchange_name,
            ExchangeType.DIRECT,
            durable=True,
        )
        logger.info("Declared durable exchange '%s'.", self._exchange_name)

    async def publish(self, event: Event) -> None:
        if self._exchange is None:
            raise RuntimeError("RabbitMQ publisher is not initialized.")

        message = Message(
            body=event.model_dump_json().encode("utf-8"),
            content_type="application/json",
            delivery_mode=DeliveryMode.PERSISTENT,
            message_id=str(event.event_id),
            type=event.event_type,
        )
        logger.info(
            "Publishing event '%s' for order %s (must_route=%s).",
            event.event_type,
            event.order_id,
            True,
        )
        await self._exchange.publish(
            message,
            routing_key=event.event_type,
            mandatory=True,
        )
        logger.info(
            "Publisher confirmed event '%s' for order %s.",
            event.event_type,
            event.order_id,
        )

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
            logger.info("Closed RabbitMQ publisher channel.")
