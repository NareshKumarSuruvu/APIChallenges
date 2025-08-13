from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
from models.user import User

class ApiKey(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    key: str = Field(index=True, unique=True)
    user_id: int = Field(foreign_key="user.id")

    user: "User" = Relationship(back_populates="apikeys")