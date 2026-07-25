from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika.abc import AbstractRobustChannel, AbstractRobustConnection, AbstractRobustExchange

from app.messaging.events import OrderAssignedEvent, OrderCreatedEvent


Event = OrderCreatedEvent | OrderAssignedEvent


class RabbitMQPublisher:
    def __init__(
        self,
        connection: AbstractRobustConnection,
        exchange_name: str = "quickbite.events",
    ) -> None:
        self._connection = connection
        self._exchange_name = exchange_name
        self._channel: AbstractRobustChannel | None = None
        self._exchange: AbstractRobustExchange | None = None

    async def initialize(self) -> None:
        self._channel = await self._connection.channel(publisher_confirms=True)
        self._exchange = await self._channel.declare_exchange(
            self._exchange_name,
            ExchangeType.DIRECT,
            durable=True,
        )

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
        await self._exchange.publish(
            message,
            routing_key=event.event_type,
            mandatory=False,
        )

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
