import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import CamelModel

Price = Annotated[Decimal | None, Field(ge=0, le=1_000_000, decimal_places=6)]


class PricingIn(CamelModel):
    """Tarifs en crédits (6 décimales max). Un champ absent = non applicable à ce modèle."""

    input_per_1k_tokens: Price = None
    output_per_1k_tokens: Price = None
    per_image: Price = None
    per_video: Price = None
    is_active: bool = True


class PricingOut(CamelModel):
    unit: str = "crédits"
    input_per_1k_tokens: float | None = None
    output_per_1k_tokens: float | None = None
    per_image: float | None = None
    per_video: float | None = None


class PricingEntryOut(CamelModel):
    model_id: str
    model_name: str
    category: str
    pricing: PricingOut | None


class WalletOut(CamelModel):
    balance: float  # crédits disponibles (solde − réservations)
    pending: float  # crédits réservés par des générations en cours


class TransactionOut(CamelModel):
    id: uuid.UUID
    date: datetime
    type: Literal["credit", "debit", "refund"]
    amount: float
    status: Literal["completed", "pending", "failed"] = "completed"
    detail: str


class RecentRequestOut(CamelModel):
    id: uuid.UUID
    date: datetime
    model: str
    category: str
    tokens: int | None
    cost: float
    status: Literal["success", "error"]


class UsagePointOut(CamelModel):
    date: str
    cost: float
    requests: int
    tokens: int
    images: int
    videos: int


class UsageSummaryOut(CamelModel):
    total_cost: float
    total_requests: int
    total_tokens: int
    images: int
    videos: int
    models_used: int


class ByModelOut(CamelModel):
    model: str
    category: str
    requests: int


class ByCategoryOut(CamelModel):
    category: str
    value: int


class MonthlyOut(CamelModel):
    month: str
    cost: float


class UsageOut(CamelModel):
    series: list[UsagePointOut]
    summary: UsageSummaryOut
    by_model: list[ByModelOut]
    by_category: list[ByCategoryOut]
    monthly: list[MonthlyOut]


class CreditRequest(CamelModel):
    amount: Decimal = Field(gt=0, le=1_000_000, decimal_places=6)
    reason: str = Field(min_length=3, max_length=150)


class AdminUserOut(CamelModel):
    id: uuid.UUID
    name: str
    email: str
    created_at: datetime
    balance: float
    requests: int
    status: Literal["active", "suspended"]


class UserStatusIn(CamelModel):
    status: Literal["active", "suspended"]
