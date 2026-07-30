from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class OrderCreatedEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: Literal["order.created"] = "order.created"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    order_id: int


class OrderAssignedEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: Literal["order.assigned"] = "order.assigned"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    order_id: int
    rider_id: int
    restaurant_latitude: float
    restaurant_longitude: float
    delivery_latitude: float
    delivery_longitude: float


class OrderPickedUpEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: Literal["order.picked_up"] = "order.picked_up"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    order_id: int


class OrderDeliveredEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: Literal["order.delivered"] = "order.delivered"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    order_id: int
