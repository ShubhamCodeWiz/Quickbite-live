from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Customer, Order, OrderStatus, Restaurant, Rider, RiderStatus
from app.schemas import OrderCreate


async def create_order(session: AsyncSession, order_data: OrderCreate) -> Order:
    customer = await session.get(Customer, order_data.customer_id)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )

    restaurant = await session.get(Restaurant, order_data.restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restaurant not found.",
        )

    order = Order(
        customer_id=order_data.customer_id,
        restaurant_id=order_data.restaurant_id,
        delivery_latitude=order_data.delivery_latitude,
        delivery_longitude=order_data.delivery_longitude,
    )
    session.add(order)

    try:
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise

    await session.refresh(order)
    return order


async def get_order(session: AsyncSession, order_id: int) -> Order:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return order


async def assign_nearest_available_rider(
    session: AsyncSession, order_id: int
) -> Order | None:
    async with session.begin():
        order_result = await session.execute(
            select(Order).where(Order.id == order_id).with_for_update()
        )
        order = order_result.scalar_one_or_none()
        if order is None:
            return None

        if order.status != OrderStatus.CREATED:
            return order

        restaurant = await session.get(Restaurant, order.restaurant_id)
        if restaurant is None:
            raise RuntimeError("Order restaurant does not exist.")

        distance_cosine = (
            func.cos(func.radians(restaurant.restaurant_latitude))
            * func.cos(func.radians(Rider.rider_latitude))
            * func.cos(
                func.radians(Rider.rider_longitude)
                - func.radians(restaurant.restaurant_longitude)
            )
            + func.sin(func.radians(restaurant.restaurant_latitude))
            * func.sin(func.radians(Rider.rider_latitude))
        )
        distance_km = 6371.0 * func.acos(
            func.least(1.0, func.greatest(-1.0, distance_cosine))
        )

        statement = (
            select(Rider)
            .where(Rider.status == RiderStatus.AVAILABLE, distance_km <= 5)
            .order_by(distance_km)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        result = await session.execute(statement)
        rider = result.scalar_one_or_none()

        if rider is None:
            return order

        order.rider_id = rider.id
        order.status = OrderStatus.ASSIGNED
        rider.status = RiderStatus.BUSY

    return order


async def pickup_order(session: AsyncSession, order_id: int) -> Order:
    async with session.begin():
        result = await session.execute(
            select(Order).where(Order.id == order_id).with_for_update()
        )
        order = result.scalar_one_or_none()
        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found.",
            )

        if order.status != OrderStatus.ASSIGNED or order.rider_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only an assigned order can be picked up.",
            )

        order.status = OrderStatus.PICKED_UP

    await session.refresh(order)
    return order


async def deliver_order(session: AsyncSession, order_id: int) -> Order:
    async with session.begin():
        order_result = await session.execute(
            select(Order).where(Order.id == order_id).with_for_update()
        )
        order = order_result.scalar_one_or_none()
        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found.",
            )

        if order.status != OrderStatus.PICKED_UP or order.rider_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only a picked-up order can be delivered.",
            )

        rider_result = await session.execute(
            select(Rider).where(Rider.id == order.rider_id).with_for_update()
        )
        rider = rider_result.scalar_one_or_none()
        if rider is None:
            raise RuntimeError("Order rider does not exist.")

        order.status = OrderStatus.DELIVERED
        rider.status = RiderStatus.AVAILABLE

    await session.refresh(order)
    return order
