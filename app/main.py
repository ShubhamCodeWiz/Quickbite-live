from contextlib import asynccontextmanager

from fastapi import FastAPI

import app.models
from app.api.orders import router as orders_router
from app.database import Base, engine

"""
export POSTGRES_PASSWORD='password'            
export DATABASE_URL="postgresql+asyncpg://quickbite_user:${POSTGRES_PASSWORD}@localhost:5433/quickbite_live"
"""

@asynccontextmanager
async def lifespan(_: FastAPI):
    # startup
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield

    # shutdown
    await engine.dispose()


app = FastAPI(title="QuickBite Live", lifespan=lifespan)
app.include_router(orders_router)
