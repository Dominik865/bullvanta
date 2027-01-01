"""Trade input validation and normalized domain model."""
from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

Side = Literal["long", "short"]


class TradeInput(BaseModel):
    symbol: str = Field(min_length=1, max_length=30)
    side: Side
    entry_price: Decimal = Field(gt=0)
    exit_price: Decimal | None = Field(default=None, gt=0)
    quantity: Decimal = Field(gt=0)
    risk_amount: Decimal | None = Field(default=None, gt=0)
    opened_at: datetime
    closed_at: datetime | None = None
    notes: str = Field(default="", max_length=5000)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_dates(self):
        if self.closed_at and self.closed_at < self.opened_at:
            raise ValueError("closed_at cannot be earlier than opened_at")
        if self.exit_price is None and self.closed_at is not None:
            raise ValueError("A closed trade must include an exit_price")
        return self
