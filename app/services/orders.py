from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Customer, Order, Restaurant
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
