from app.schemas.common import CamelModel


class InstalledModelOut(CamelModel):
    name: str
    size_bytes: int | None


class EngineStatusOut(CamelModel):
    key: str
    name: str
    integrated: bool  # un adaptateur existe dans le code
    status: str  # online | offline | not_integrated
    detail: str


class HealthReportOut(CamelModel):
    reachable: bool
    installed: bool
    operational: bool
    status: str
    detail: str
