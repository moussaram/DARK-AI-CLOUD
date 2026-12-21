import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.auth import Name
from app.schemas.common import CamelModel


class ApiKeyCreateRequest(CamelModel):
    name: Name


class ApiKeyOut(CamelModel):
    id: uuid.UUID
    name: str
    prefix: str
    secret: str | None = Field(default=None, description="Renvoyé une seule fois, à la création")
    created_at: datetime
    last_used_at: datetime | None = None
    status: Literal["active", "revoked"]
