"""Orchestration facturée d'une génération : réservation → appel moteur → règlement (ou libération)."""
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.core.money import estimate_tokens
from app.database.models import ApiKey, Generation, User
from app.engines.base import EngineError, Usage
from app.services import billing_service as billing
from app.services import pricing_service
from app.services.billing_service import Rate, compute_cost
from app.services.model_router import ResolvedModel

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Ticket:
    generation_id: uuid.UUID
    rate: Rate
    est_prompt_tokens: int


def begin(db: Session, *, user: User, key: ApiKey | None, target: ResolvedModel, request_id: str, chars_in: int,
          messages: int, max_out: int, stream: bool, idempotency_key: str | None) -> Ticket:
    rate = pricing_service.active_rate(db, target.model)
    est_in = estimate_tokens(chars_in) + 4 * messages
    reserve = compute_cost(rate, est_in, max_out).micro
    gen = billing.begin_generation(
        db, user_id=user.id, api_key_id=key.id if key else None, model_id=target.model.id, model_slug=target.model.slug,
        category=target.model.category, request_id=request_id, is_stream=stream, reserve_micro=reserve,
        idempotency_key=idempotency_key)
    return Ticket(gen.id, rate, est_in)


def settle(maker: sessionmaker[Session], ticket: Ticket, usage: Usage | None, output_chars: int) -> Generation | None:
    """Règle selon les compteurs du moteur ; à défaut, estimation (marquée comme telle dans l'enregistrement)."""
    if usage is not None and usage.known:
        prompt, completion, estimated = usage.prompt_tokens, usage.completion_tokens, False
    else:
        prompt, completion, estimated = ticket.est_prompt_tokens, (estimate_tokens(output_chars) if output_chars else 0), True
    with maker() as db:
        return billing.settle_generation(db, ticket.generation_id, rule=ticket.rate, prompt_tokens=prompt,
                                         completion_tokens=completion, estimated=estimated)


def fail(maker: sessionmaker[Session], ticket: Ticket, error: BaseException | str) -> None:
    code = error if isinstance(error, str) else (error.code if isinstance(error, EngineError) else
                                                  "cancelled" if not isinstance(error, Exception) else "internal_error")
    with maker() as db:
        billing.fail_generation(db, ticket.generation_id, code)


async def run_billed(maker: sessionmaker[Session], ticket: Ticket, call: Callable):
    """Exécute un appel moteur non-streamé : libère la réservation en cas d'échec, règle sinon."""
    try:
        result = await call()
    except BaseException as exc:  # noqa: BLE001 - y compris l'annulation : la réservation doit toujours être libérée
        fail(maker, ticket, exc)
        raise
    settle(maker, ticket, result.usage, len(result.content))
    return result
