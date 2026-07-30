import asyncio
import json
import logging

from aio_pika import ExchangeType
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage, AbstractRobustConnection
from aio_pika.exceptions import AMQPException
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database import AsyncSessionLocal
from app.messaging.connection import create_rabbitmq_connection
from app.messaging.events import (
    OrderAssignedEvent,
    OrderDeliveredEvent,
    OrderPickedUpEvent,
)
from app.models import Rider


logger = logging.getLogger(__name__)


class NotificationWorker:
    queue_name = "notification.worker"
    exchange_name = "quickbite.events"
    prefetch_count = 1

    def __init__(self, connection: AbstractRobustConnection) -> None:
        self._connection = connection
        self._channel: AbstractChannel | None = None
        self._queue = None

    async def initialize(self) -> None:
        logger.info("Initializing notification worker.")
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
        for routing_key in ("order.assigned", "order.picked_up", "order.delivered"):
            await self._queue.bind(exchange, routing_key=routing_key)
            logger.info(
                "Bound queue '%s' to exchange '%s' with routing key '%s'.",
                self.queue_name,
                self.exchange_name,
                routing_key,
            )

    async def start(self) -> None:
        if self._queue is None:
            raise RuntimeError("Notification worker is not initialized.")

        await self._queue.consume(self.handle_message)
        logger.info("Worker started and is consuming queue '%s'.", self.queue_name)
        await asyncio.Future()

    async def handle_message(self, message: AbstractIncomingMessage) -> None:
        logger.info("Received message with delivery tag %s.", message.delivery_tag)
        try:
            event = self._parse_event(message.body)
        except (json.JSONDecodeError, ValidationError, ValueError):
            logger.warning("Rejected invalid notification message without requeue.")
            await message.reject(requeue=False)
            return

        logger.info("Preparing notifications for order %s.", event.order_id)
        try:
            if isinstance(event, OrderAssignedEvent):
                await self._handle_order_assigned(event)
            elif isinstance(event, OrderPickedUpEvent):
                logger.info("Customer notification: Order %s has been picked up.", event.order_id)
            else:
                logger.info("Customer notification: Order %s has been delivered.", event.order_id)

            await message.ack()
            logger.info("Acknowledged %s for order %s.", event.event_type, event.order_id)
        except (AMQPException, ConnectionError, OSError, TimeoutError, SQLAlchemyError):
            logger.exception(
                "Temporary failure for order %s; requeueing message.", event.order_id
            )
            await message.nack(requeue=True)

    @staticmethod
    def _parse_event(
        body: bytes,
    ) -> OrderAssignedEvent | OrderPickedUpEvent | OrderDeliveredEvent:
        payload = json.loads(body)
        event_type = payload.get("event_type")
        event_models = {
            "order.assigned": OrderAssignedEvent,
            "order.picked_up": OrderPickedUpEvent,
            "order.delivered": OrderDeliveredEvent,
        }
        event_model = event_models.get(event_type)
        if event_model is None:
            raise ValueError(f"Unsupported event type: {event_type}")

        return event_model.model_validate(payload)

    async def _handle_order_assigned(self, event: OrderAssignedEvent) -> None:
        rider_name = await self._get_rider_name(event.rider_id)
        if rider_name is None:
            logger.warning(
                "Rider %s no longer exists; skipping notifications for order %s.",
                event.rider_id,
                event.order_id,
            )
            return

        logger.info(
            "Customer notification for order %s: %s is assigned to your delivery.",
            event.order_id,
            rider_name,
        )
        logger.info(
            "Rider notification for %s: order %s assigned. Pickup: (%s, %s). "
            "Delivery: (%s, %s).",
            rider_name,
            event.order_id,
            event.restaurant_latitude,
            event.restaurant_longitude,
            event.delivery_latitude,
            event.delivery_longitude,
        )

    async def _get_rider_name(self, rider_id: int) -> str | None:
        async with AsyncSessionLocal() as session:
            rider = await session.get(Rider, rider_id)
            return None if rider is None else rider.name

    async def stop(self) -> None:
        if self._channel is not None:
            await self._channel.close()
        await self._connection.close()
        logger.info("Stopped notification worker.")


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("Starting notification worker.")
    connection = await create_rabbitmq_connection()
    worker = NotificationWorker(connection)
    await worker.initialize()

    try:
        await worker.start()
    finally:
        await worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
