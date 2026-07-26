import os
import logging

import aio_pika
from aio_pika.abc import AbstractRobustConnection


logger = logging.getLogger(__name__)


async def create_rabbitmq_connection() -> AbstractRobustConnection:
    rabbitmq_url = os.getenv("RABBITMQ_URL")
    if rabbitmq_url is None:
        raise RuntimeError("RABBITMQ_URL environment variable is required.")

    logger.info("Connecting to RabbitMQ.")
    connection = await aio_pika.connect_robust(rabbitmq_url)
    logger.info("Connected to RabbitMQ.")
    return connection
