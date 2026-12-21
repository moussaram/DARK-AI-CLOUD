from enum import StrEnum


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"


class Scope(StrEnum):
    INFERENCE = "inference"  # appeler les modèles via /v1/*
    READ_USAGE = "read_usage"


DEFAULT_KEY_SCOPES = [Scope.INFERENCE.value]
