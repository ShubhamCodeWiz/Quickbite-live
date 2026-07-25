from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.orders import router as orders_router
from app.database import engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield

    await engine.dispose()


app = FastAPI(title="QuickBite Live", lifespan=lifespan)
app.include_router(orders_router)
