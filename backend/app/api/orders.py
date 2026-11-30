"""Order history and demo-reset endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import DemoOrder
from app.db.session import get_db

router = APIRouter(prefix="/orders", tags=["orders"])


class OrderOut(BaseModel):
    id: int
    session_id: str
    platform: str
    delivery_address: str
    items_total_rupees: float
    delivery_fee_rupees: float
    platform_fee_rupees: float
    packaging_fee_rupees: float
    tax_rupees: float
    discount_rupees: float
    grand_total_rupees: float
    status: str


def _to_out(o: DemoOrder) -> OrderOut:
    def r(p: int) -> float:
        return round(p / 100, 2)
    return OrderOut(
        id=o.id,
        session_id=o.session_id,
        platform=o.platform.value,
        delivery_address=o.delivery_address,
        items_total_rupees=r(o.items_total_paise),
        delivery_fee_rupees=r(o.delivery_fee_paise),
        platform_fee_rupees=r(o.platform_fee_paise),
        packaging_fee_rupees=r(o.packaging_fee_paise),
        tax_rupees=r(o.tax_paise),
        discount_rupees=r(o.discount_paise),
        grand_total_rupees=r(o.grand_total_paise),
        status=o.status.value,
    )


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)) -> OrderOut:
    order = db.get(DemoOrder, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _to_out(order)


@router.get("", response_model=list[OrderOut])
def list_orders(
    session_id: str | None = None,
    db: Session = Depends(get_db),
) -> list[OrderOut]:
    q = db.query(DemoOrder)
    if session_id:
        q = q.filter(DemoOrder.session_id == session_id)
    return [_to_out(o) for o in q.order_by(DemoOrder.id.desc()).limit(50)]
