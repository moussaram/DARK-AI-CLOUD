import uuid
from typing import Literal

from app.schemas.common import CamelModel

ManagerAction = Literal["verify", "download", "cancel", "deploy", "stop", "restart", "test", "delete"]


class DownloadState(CamelModel):
    status: Literal["none", "downloading", "completed", "failed", "cancelled"]
    progress: int


class ManagedModelOut(CamelModel):
    """Format du type ManagedModel du frontend."""

    id: str
    name: str
    hf_repo: str
    model_id: str
    license: str
    category: str
    weights_format: str
    engine: str
    download: DownloadState
    deploy: Literal["not_deployed", "deploying", "deployed", "stopped", "error"]
    is_public: bool = False
    last_test: dict | None = None  # {ok, prompt, output, latencyMs, promptTokens, completionTokens, at}


class CheckOut(CamelModel):
    name: str
    status: Literal["ok", "warning", "fail"]
    detail: str


class ActionResultOut(CamelModel):
    model: ManagedModelOut | None  # None après une suppression
    checks: list[CheckOut] | None = None
    job_id: uuid.UUID | None = None
    message: str = ""
