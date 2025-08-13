from sqlmodel import SQLModel, Field
from pydantic import BaseModel, conint
from enum import Enum
from typing import Optional
from datetime import datetime

class OrderStatus(str, Enum):
    pending = "pending"
    confirmed = "confirmed"
    paid = "paid"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"

class Order(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    product_id: int
    quantity: int = Field(gt=0)
    status: OrderStatus = Field(default=OrderStatus.pending)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class OrderCreate(BaseModel):
    product_id: int
    quantity: conint(gt=0)

class OrderUpdate(BaseModel):
    quantity: Optional[conint(gt=0)] = None
    status: Optional[OrderStatus] = None