import asyncio

from aio_pika import ExchangeType
from aio_pika.abc import AbstractIncomingMessage, AbstractRobustChannel, AbstractRobustConnection
from aio_pika.exceptions import AMQPException
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database import AsyncSessionLocal
from app.messaging.connection import create_rabbitmq_connection
from app.messaging.events import OrderAssignedEvent, OrderCreatedEvent
from app.messaging.publisher import RabbitMQPublisher
from app.models import OrderStatus, Restaurant
from app.services.orders import assign_nearest_available_rider


class RiderAssignmentWorker:
    queue_name = "rider.assignment.worker"
    exchange_name = "quickbite.events"
    prefetch_count = 1

    def __init__(self, connection: AbstractRobustConnection) -> None:
        self._connection = connection
        self._publisher = RabbitMQPublisher(connection, self.exchange_name)
        self._channel: AbstractRobustChannel | None = None
        self._queue = None

    async def initialize(self) -> None:
        self._channel = await self._connection.channel()
        await self._channel.set_qos(prefetch_count=self.prefetch_count)
        exchange = await self._channel.declare_exchange(
            self.exchange_name,
            ExchangeType.DIRECT,
            durable=True,
        )
        self._queue = await self._channel.declare_queue(self.queue_name, durable=True)
        await self._queue.bind(exchange, routing_key="order.created")
        await self._publisher.initialize()

    async def start(self) -> None:
        if self._queue is None:
            raise RuntimeError("Rider assignment worker is not initialized.")

        await self._queue.consume(self.handle_message)
        await asyncio.Future()

    async def handle_message(self, message: AbstractIncomingMessage) -> None:
        try:
            event = OrderCreatedEvent.model_validate_json(message.body)
        except ValidationError:
            await message.reject(requeue=False)
            return

        try:
            assigned_event = await self._assign_rider(event)
            if assigned_event is not None:
                await self._publisher.publish(assigned_event)

            await message.ack()
        except (AMQPException, ConnectionError, OSError, TimeoutError, SQLAlchemyError):
            await message.nack(requeue=True)

    async def _assign_rider(self, event: OrderCreatedEvent) -> OrderAssignedEvent | None:
        async with AsyncSessionLocal() as session:
            order = await assign_nearest_available_rider(session, event.order_id)
            if order is None or order.status != OrderStatus.ASSIGNED or order.rider_id is None:
                return None

            restaurant = await session.get(Restaurant, order.restaurant_id)
            if restaurant is None:
                raise RuntimeError("Order restaurant does not exist.")

            return OrderAssignedEvent(
                order_id=order.id,
                rider_id=order.rider_id,
                restaurant_latitude=restaurant.restaurant_latitude,
                restaurant_longitude=restaurant.restaurant_longitude,
                delivery_latitude=order.delivery_latitude,
                delivery_longitude=order.delivery_longitude,
            )

    async def stop(self) -> None:
        await self._publisher.close()
        if self._channel is not None:
            await self._channel.close()
        await self._connection.close()


async def main() -> None:
    connection = await create_rabbitmq_connection()
    worker = RiderAssignmentWorker(connection)
    await worker.initialize()

    try:
        await worker.start()
    finally:
        await worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
