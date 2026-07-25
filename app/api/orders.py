from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import OrderCreate, OrderDetailResponse, OrderCreateResponse
from app.services.orders import create_order, get_order


router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_order_endpoint(
    order_data: OrderCreate,
    session: AsyncSession = Depends(get_db),
) -> OrderCreateResponse:
    order = await create_order(session, order_data)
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
