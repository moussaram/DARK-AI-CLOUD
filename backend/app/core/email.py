import logging
import sys
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmailSender(Protocol):
    def send_password_reset(self, to: str, link: str) -> None: ...


class DevConsoleEmailSender:
    """Développement uniquement : affiche le lien sur la sortie d'erreur (aucun e-mail envoyé)."""

    def send_password_reset(self, to: str, link: str) -> None:
        print(f"[DEV] Lien de réinitialisation pour {to} : {link}", file=sys.stderr)


class UnconfiguredEmailSender:
    def send_password_reset(self, to: str, link: str) -> None:
        logger.warning("Aucun service e-mail configuré : le lien de réinitialisation n'a pas été envoyé")


def get_email_sender() -> EmailSender:
    return DevConsoleEmailSender() if get_settings().app_env == "development" else UnconfiguredEmailSender()
