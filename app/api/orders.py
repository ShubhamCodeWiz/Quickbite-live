from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import OrderCreate, OrderResponse
from app.services.orders import create_order


router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order_endpoint(
    order_data: OrderCreate,
    session: AsyncSession = Depends(get_db),
) -> OrderResponse:
    order = await create_order(session, order_data)
    return OrderResponse(id=order.id, status=order.status)
