from datetime import datetime
from enum import Enum

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


# Rider.status -> (available/busy/offline)
class RiderStatus(str, Enum):
    AVAILABLE = "available"
    BUSY = "busy"
    OFFLINE = "offline"


# Order.status -> (created/assigned/delivering/delivered)
class OrderStatus(str, Enum):
    CREATED = "created"
    ASSIGNED = "assigned"
    DELIVERING = "delivering"
    DELIVERED = "delivered"


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint(
            "restaurant_latitude BETWEEN -90 AND 90", name="restaurant_latitude_range"
        ),
        CheckConstraint(
            "restaurant_longitude BETWEEN -180 AND 180", name="restaurant_longitude_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    restaurant_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    restaurant_longitude: Mapped[float] = mapped_column(Float, nullable=False)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class Rider(Base):
    __tablename__ = "riders"
    __table_args__ = (
        CheckConstraint("rider_latitude BETWEEN -90 AND 90", name="rider_latitude_range"),
        CheckConstraint("rider_longitude BETWEEN -180 AND 180", name="rider_longitude_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    rider_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    rider_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[RiderStatus] = mapped_column(
        SAEnum(
            RiderStatus,
            name="rider_status",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        default=RiderStatus.AVAILABLE,
        server_default=RiderStatus.AVAILABLE.value,
        nullable=False,
    )


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("delivery_latitude BETWEEN -90 AND 90", name="delivery_latitude_range"),
        CheckConstraint(
            "delivery_longitude BETWEEN -180 AND 180", name="delivery_longitude_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), nullable=False)
    rider_id: Mapped[int | None] = mapped_column(ForeignKey("riders.id"), nullable=True)
    delivery_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[OrderStatus] = mapped_column(
        SAEnum(
            OrderStatus,
            name="order_status",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        default=OrderStatus.CREATED,
        server_default=OrderStatus.CREATED.value,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
