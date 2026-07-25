from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.orders import router as orders_router
from app.database import engine
from app.messaging.connection import create_rabbitmq_connection
from app.messaging.publisher import RabbitMQPublisher


@asynccontextmanager
async def lifespan(app: FastAPI):
    rabbitmq_connection = await create_rabbitmq_connection()
    rabbitmq_publisher = RabbitMQPublisher(rabbitmq_connection)
    await rabbitmq_publisher.initialize()
    app.state.rabbitmq_publisher = rabbitmq_publisher

    try:
        yield
    finally:
        await rabbitmq_publisher.close()
        await rabbitmq_connection.close()
        await engine.dispose()


app = FastAPI(title="QuickBite Live", lifespan=lifespan)
app.include_router(orders_router)
