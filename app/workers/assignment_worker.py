import asyncio
import logging

from aio_pika import ExchangeType
from aio_pika.abc import AbstractIncomingMessage, AbstractChannel, AbstractRobustConnection
from aio_pika.exceptions import AMQPException
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database import AsyncSessionLocal
from app.messaging.connection import create_rabbitmq_connection
from app.messaging.events import OrderAssignedEvent, OrderCreatedEvent
from app.messaging.publisher import RabbitMQPublisher
from app.models import OrderStatus, Restaurant
from app.services.orders import assign_nearest_available_rider


logger = logging.getLogger(__name__)


class RiderAssignmentWorker:
    queue_name = "rider.assignment.worker"
    exchange_name = "quickbite.events"
    prefetch_count = 1

    def __init__(self, connection: AbstractRobustConnection) -> None:
        self._connection = connection
        self._publisher = RabbitMQPublisher(connection, self.exchange_name)
        self._channel: AbstractChannel | None = None
        self._queue = None

    async def initialize(self) -> None:
        logger.info("Initializing rider assignment worker.")
        self._channel = await self._connection.channel()
        await self._channel.set_qos(prefetch_count=self.prefetch_count)
        logger.info("Set prefetch count to %s.", self.prefetch_count)
        exchange = await self._channel.declare_exchange(
            self.exchange_name,
            ExchangeType.DIRECT,
            durable=True,
        )
        logger.info("Declared durable exchange '%s'.", self.exchange_name)
        self._queue = await self._channel.declare_queue(self.queue_name, durable=True)
        logger.info("Declared durable queue '%s'.", self.queue_name)
        await self._queue.bind(exchange, routing_key="order.created")
        logger.info(
            "Bound queue '%s' to exchange '%s' with routing key 'order.created'.",
            self.queue_name,
            self.exchange_name,
        )
        await self._publisher.initialize()

    async def start(self) -> None:
        if self._queue is None:
            raise RuntimeError("Rider assignment worker is not initialized.")

        await self._queue.consume(self.handle_message)
        logger.info("Worker started and is consuming queue '%s'.", self.queue_name)
        await asyncio.Future()

    async def handle_message(self, message: AbstractIncomingMessage) -> None:
        logger.info("Received message with delivery tag %s.", message.delivery_tag)
        try:
            event = OrderCreatedEvent.model_validate_json(message.body)
        except ValidationError:
            logger.warning("Rejected invalid order.created message without requeue.")
            await message.reject(requeue=False)
            return

        logger.info("Processing order %s.", event.order_id)
        try:
            assigned_event = await self._assign_rider(event)
            if assigned_event is not None:
                logger.info(
                    "Assigned rider %s to order %s.",
                    assigned_event.rider_id,
                    assigned_event.order_id,
                )
                await self._publisher.publish(assigned_event)

            await message.ack()
            logger.info("Acknowledged order.created for order %s.", event.order_id)
        except (AMQPException, ConnectionError, OSError, TimeoutError, SQLAlchemyError):
            logger.exception(
                "Temporary failure for order %s; requeueing message.", event.order_id
            )
            await message.nack(requeue=True)

    async def _assign_rider(self, event: OrderCreatedEvent) -> OrderAssignedEvent | None:
        async with AsyncSessionLocal() as session:
            order = await assign_nearest_available_rider(session, event.order_id)
            if order is None:
                logger.warning("Order %s no longer exists; no rider assigned.", event.order_id)
                return None

            if order.status == OrderStatus.CREATED:
                logger.info("No available rider found within 5 km for order %s.", order.id)
                return None

            if order.status != OrderStatus.ASSIGNED or order.rider_id is None:
                logger.info(
                    "Order %s is already in '%s' state; skipping assignment.",
                    order.id,
                    order.status.value,
                )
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
        logger.info("Stopped rider assignment worker.")


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("Starting rider assignment worker.")
    connection = await create_rabbitmq_connection()
    worker = RiderAssignmentWorker(connection)
    await worker.initialize()

    try:
        await worker.start()
    finally:
        await worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
