from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class TransactionCreate(BaseModel):
    user_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0)
    method: str = Field(min_length=1, max_length=50)
    utr: str = Field(min_length=1, max_length=100)
    paid_at: datetime


class TransactionResponse(BaseModel):
    id: int
    user_id: int
    amount: Decimal
    method: str
    utr: str
    paid_at: datetime

    model_config = ConfigDict(from_attributes=True)