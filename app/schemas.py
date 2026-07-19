from pydantic import BaseModel, Field

from app.models import OrderStatus


class OrderCreate(BaseModel):
    customer_id: int = Field(gt=0)
    restaurant_id: int = Field(gt=0)
    delivery_latitude: float = Field(ge=-90, le=90)
    delivery_longitude: float = Field(ge=-180, le=180)


class OrderResponse(BaseModel):
    id: int
    status: OrderStatus
