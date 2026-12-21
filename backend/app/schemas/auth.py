import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field

from app.schemas.common import CamelModel

_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def _email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not _EMAIL.match(value):
        raise ValueError("adresse e-mail invalide")
    return value


def _password(value: str) -> str:
    if len(value) < 8 or len(value) > 128:
        raise ValueError("le mot de passe doit contenir entre 8 et 128 caractères")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("utilisez au moins une lettre et un chiffre")
    return value


def _name(value: str) -> str:
    value = " ".join(value.split())
    if len(value) < 2 or len(value) > 80:
        raise ValueError("le nom doit contenir entre 2 et 80 caractères")
    return value


Email = Annotated[str, AfterValidator(_email)]
NewPassword = Annotated[str, AfterValidator(_password)]
Name = Annotated[str, AfterValidator(_name)]


class RegisterRequest(CamelModel):
    name: Name
    email: Email
    password: NewPassword


class LoginRequest(CamelModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(CamelModel):
    email: Email


class ResetPasswordRequest(CamelModel):
    token: str = Field(min_length=10, max_length=200)
    password: NewPassword


class ProfileUpdateRequest(CamelModel):
    name: Name
    email: Email


class PasswordChangeRequest(CamelModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword


class UserOut(CamelModel):
    id: uuid.UUID
    name: str
    email: str
    role: str
    created_at: datetime
