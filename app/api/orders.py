from asyncio import TimeoutError

from aio_pika.exceptions import AMQPException
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.messaging.events import (
    OrderCreatedEvent,
    OrderDeliveredEvent,
    OrderPickedUpEvent,
)
from app.messaging.publisher import RabbitMQPublisher
from app.schemas import OrderCreate, OrderDetailResponse, OrderCreateResponse
from app.services.orders import create_order, deliver_order, get_order, pickup_order


router = APIRouter(prefix="/orders", tags=["orders"])


def get_publisher(request: Request) -> RabbitMQPublisher:
    return request.app.state.rabbitmq_publisher


@router.post("", response_model=OrderCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_order_endpoint(
    order_data: OrderCreate,
    session: AsyncSession = Depends(get_db),
    publisher: RabbitMQPublisher = Depends(get_publisher),
) -> OrderCreateResponse:
    order = await create_order(session, order_data)

    try:
        await publisher.publish(OrderCreatedEvent(order_id=order.id))
    except (AMQPException, ConnectionError, OSError, TimeoutError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Order was saved, but order event publishing failed.",
        ) from error

    return OrderCreateResponse(id=order.id, status=order.status)


@router.get(
    "/{order_id}",
    response_model=OrderDetailResponse,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Order not found."}},
)
async def get_order_endpoint(
    order_id: int,
    session: AsyncSession = Depends(get_db),
) -> OrderDetailResponse:
    order = await get_order(session, order_id)
    return OrderDetailResponse(
        id=order.id,
        customer_id=order.customer_id,
        restaurant_id=order.restaurant_id,
        rider_id=order.rider_id,
        delivery_latitude=order.delivery_latitude,
        delivery_longitude=order.delivery_longitude,
        status=order.status,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


@router.post(
    "/{order_id}/pickup",
    response_model=OrderDetailResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Order not found."},
        status.HTTP_409_CONFLICT: {"description": "Order cannot be picked up."},
    },
)
async def pickup_order_endpoint(
    order_id: int,
    session: AsyncSession = Depends(get_db),
    publisher: RabbitMQPublisher = Depends(get_publisher),
) -> OrderDetailResponse:
    order = await pickup_order(session, order_id)

    try:
        await publisher.publish(OrderPickedUpEvent(order_id=order.id))
    except (AMQPException, ConnectionError, OSError, TimeoutError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Order was updated, but order event publishing failed.",
        ) from error

    return OrderDetailResponse(
        id=order.id,
        customer_id=order.customer_id,
        restaurant_id=order.restaurant_id,
        rider_id=order.rider_id,
        delivery_latitude=order.delivery_latitude,
        delivery_longitude=order.delivery_longitude,
        status=order.status,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


@router.post(
    "/{order_id}/deliver",
    response_model=OrderDetailResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Order not found."},
        status.HTTP_409_CONFLICT: {"description": "Order cannot be delivered."},
    },
)
async def deliver_order_endpoint(
    order_id: int,
    session: AsyncSession = Depends(get_db),
    publisher: RabbitMQPublisher = Depends(get_publisher),
) -> OrderDetailResponse:
    order = await deliver_order(session, order_id)

    try:
        await publisher.publish(OrderDeliveredEvent(order_id=order.id))
    except (AMQPException, ConnectionError, OSError, TimeoutError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Order was updated, but order event publishing failed.",
        ) from error

    return OrderDetailResponse(
        id=order.id,
        customer_id=order.customer_id,
        restaurant_id=order.restaurant_id,
        rider_id=order.rider_id,
        delivery_latitude=order.delivery_latitude,
        delivery_longitude=order.delivery_longitude,
        status=order.status,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )
