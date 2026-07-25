from datetime import datetime

from pydantic import BaseModel, Field

from app.models import OrderStatus


class OrderCreate(BaseModel):
    customer_id: int = Field(gt=0)
    restaurant_id: int = Field(gt=0)
    delivery_latitude: float = Field(ge=-90, le=90)
    delivery_longitude: float = Field(ge=-180, le=180)


class OrderCreateResponse(BaseModel):
    id: int
    status: OrderStatus


class OrderDetailResponse(BaseModel):
    id: int
    customer_id: int
    restaurant_id: int
    rider_id: int | None
    delivery_latitude: float
    delivery_longitude: float
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
