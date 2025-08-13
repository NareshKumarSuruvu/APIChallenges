from typing import Optional
from sqlmodel import SQLModel, Field
from pydantic import BaseModel, constr, confloat, conint

class Product(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    sku: str = Field(index=True, unique=True)  # Stock Keeping Unit, must be unique
    description: str
    price: float = Field(gt=0)  # Price must be greater than 0
    stock: int = Field(ge=0)  # Stock must be non-negative


class ProductCreate(BaseModel):
    sku: constr(min_length=1)  # SKU cannot be empty
    name: str = Field(..., min_length=3)  # Name cannot be empty
    description: constr(min_length=3)
    price: confloat(gt=0)
    stock: conint(ge=0)

class ProductUpdate(BaseModel):
    sku: Optional[constr(min_length=1)] = None
    sku: Optional[constr(min_length=3)] = None
    name: Optional[str] = None
    price: Optional[confloat(gt=0)] = None
    stock: Optional[conint(ge=0)] = None