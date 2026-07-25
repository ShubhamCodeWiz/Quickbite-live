import os

import aio_pika
from aio_pika.abc import AbstractRobustConnection


async def create_rabbitmq_connection() -> AbstractRobustConnection:
    rabbitmq_url = os.getenv("RABBITMQ_URL")
    if rabbitmq_url is None:
        raise RuntimeError("RABBITMQ_URL environment variable is required.")

    return await aio_pika.connect_robust(rabbitmq_url)
