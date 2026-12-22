"""Moteur comptable : réservation, débit, libération, remboursement, crédit.

Invariants (garantis aussi par des contraintes CHECK en base) :
  balance >= 0 ; reserved >= 0 ; reserved <= balance.
Toute opération verrouille la ligne du portefeuille (SELECT … FOR UPDATE sur PostgreSQL), écrit une ligne
immuable dans wallet_ledger et est idempotente grâce à la clé d'idempotence unique du journal."""
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError
from app.core.money import ceil_div
from app.core.time import utcnow
from app.database.models import Generation, PricingRule, UsageRecord, Wallet, WalletLedger


class InsufficientCreditsError(AppError):
    status_code = 402
    error_type = "insufficient_quota"
    code = "insufficient_credits"


class IdempotencyConflictError(AppError):
    status_code = 409
    code = "idempotency_conflict"


@dataclass(frozen=True)
class Rate:
    """Tarif figé au début de la requête (indépendant de la session base de données)."""

    input_per_1k_micro: int
    output_per_1k_micro: int


@dataclass(frozen=True)
class Cost:
    micro: int
    input_price: int
    output_price: int


def compute_cost(rule: Rate | PricingRule, prompt_tokens: int, completion_tokens: int) -> Cost:
    """Coût = tokens_entrée/1000 × prix_entrée + tokens_sortie/1000 × prix_sortie (arrondi à l'unité supérieure)."""
    pin, pout = rule.input_per_1k_micro or 0, rule.output_per_1k_micro or 0
    return Cost(ceil_div(prompt_tokens * pin, 1000) + ceil_div(completion_tokens * pout, 1000), pin, pout)


# ---------- portefeuille ----------

def create_wallet(db: Session, user_id: uuid.UUID) -> Wallet:
    wallet = Wallet(user_id=user_id, balance_micro=0, reserved_micro=0)
    db.add(wallet)
    db.flush()
    return wallet


def locked_wallet(db: Session, user_id: uuid.UUID) -> Wallet:
    stmt = select(Wallet).where(Wallet.user_id == user_id).with_for_update()
    wallet = db.scalar(stmt)
    if wallet is None:
        try:
            wallet = create_wallet(db, user_id)
        except IntegrityError:  # créé en parallèle par une autre requête
            db.rollback()
            wallet = db.scalar(stmt)
    return wallet


def get_wallet(db: Session, user_id: uuid.UUID) -> Wallet:
    wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id))
    return wallet or create_wallet(db, user_id)


def _entry(db: Session, wallet: Wallet, entry_type: str, amount: int, *, key: str | None = None,
           ref_type: str | None = None, ref_id: str | None = None, description: str = "") -> WalletLedger:
    row = WalletLedger(
        wallet_id=wallet.id, user_id=wallet.user_id, entry_type=entry_type, amount_micro=amount,
        balance_after_micro=wallet.balance_micro, reserved_after_micro=wallet.reserved_micro,
        reference_type=ref_type, reference_id=ref_id, idempotency_key=key, description=description[:200],
    )
    db.add(row)
    return row


def _existing(db: Session, key: str) -> WalletLedger | None:
    return db.scalar(select(WalletLedger).where(WalletLedger.idempotency_key == key))


# ---------- crédits ----------

def credit(db: Session, user_id: uuid.UUID, amount: int, *, idempotency_key: str, description: str,
           entry_type: str = "credit", ref_type: str | None = None, ref_id: str | None = None) -> tuple[WalletLedger, bool]:
    """Ajoute des crédits. Rejouer la même clé ne crédite pas deux fois (renvoie l'écriture initiale)."""
    if amount <= 0:
        raise AppError("Le montant doit être strictement positif.", code="invalid_amount")
    wallet = locked_wallet(db, user_id)
    previous = _existing(db, idempotency_key)
    if previous is not None:
        if previous.user_id != user_id or previous.amount_micro != amount or previous.entry_type != entry_type:
            raise IdempotencyConflictError("Cette clé d'idempotence a déjà été utilisée pour une autre opération.")
        return previous, True
    wallet.balance_micro += amount
    entry = _entry(db, wallet, entry_type, amount, key=idempotency_key, ref_type=ref_type, ref_id=ref_id,
                   description=description)
    db.flush()
    return entry, False


# ---------- cycle d'une génération ----------

def begin_generation(db: Session, *, user_id: uuid.UUID, api_key_id: uuid.UUID | None, model_id: uuid.UUID,
                     model_slug: str, category: str, request_id: str, is_stream: bool, reserve_micro: int,
                     idempotency_key: str | None) -> Generation:
    """Crée la génération et réserve les crédits (transaction validée avant tout appel au moteur)."""
    if idempotency_key:
        dup = db.scalar(select(Generation.id).where(Generation.user_id == user_id,
                                                    Generation.idempotency_key == idempotency_key))
        if dup:
            raise IdempotencyConflictError("Une requête avec cette clé d'idempotence existe déjà.")
    wallet = locked_wallet(db, user_id)
    available = wallet.balance_micro - wallet.reserved_micro
    if reserve_micro > available:
        db.rollback()
        raise InsufficientCreditsError("Crédits insuffisants pour cette requête. Rechargez votre portefeuille.")
    gen = Generation(user_id=user_id, api_key_id=api_key_id, model_id=model_id, model_slug=model_slug,
                     category=category, request_id=request_id, is_stream=is_stream, reserved_micro=reserve_micro,
                     idempotency_key=idempotency_key, status="running")
    db.add(gen)
    db.flush()
    if reserve_micro > 0:
        wallet.reserved_micro += reserve_micro
        _entry(db, wallet, "reserve", reserve_micro, key=f"gen:{gen.id}:reserve", ref_type="generation",
               ref_id=str(gen.id), description=f"Réservation {model_slug}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise IdempotencyConflictError("Une requête avec cette clé d'idempotence existe déjà.") from None
    return gen


def _locked_running(db: Session, generation_id: uuid.UUID) -> tuple[Generation, Wallet] | None:
    gen = db.scalar(select(Generation).where(Generation.id == generation_id).with_for_update())
    if gen is None or gen.status != "running":
        return None  # déjà réglée ou annulée : l'opération est un no-op (idempotence)
    return gen, locked_wallet(db, gen.user_id)


def settle_generation(db: Session, generation_id: uuid.UUID, *, rule: Rate, prompt_tokens: int,
                      completion_tokens: int, estimated: bool) -> Generation | None:
    """Libère la réservation puis débite le coût réel (plafonné au solde disponible, l'écart est tracé)."""
    locked = _locked_running(db, generation_id)
    if locked is None:
        return None
    gen, wallet = locked
    cost = compute_cost(rule, prompt_tokens, completion_tokens)

    if gen.reserved_micro > 0:
        wallet.reserved_micro -= gen.reserved_micro
        _entry(db, wallet, "release", gen.reserved_micro, key=f"gen:{gen.id}:release", ref_type="generation",
               ref_id=str(gen.id), description=f"Libération {gen.model_slug}")
    debit = min(cost.micro, wallet.balance_micro - wallet.reserved_micro)
    if debit > 0:
        wallet.balance_micro -= debit
        _entry(db, wallet, "debit", debit, key=f"gen:{gen.id}:debit", ref_type="generation", ref_id=str(gen.id),
               description=f"Utilisation {gen.model_slug}")
    db.add(UsageRecord(
        generation_id=gen.id, user_id=gen.user_id, model_slug=gen.model_slug, category=gen.category,
        prompt_tokens=prompt_tokens, completion_tokens=completion_tokens, input_price_per_1k_micro=cost.input_price,
        output_price_per_1k_micro=cost.output_price, cost_micro=debit, uncollected_micro=cost.micro - debit))
    gen.status, gen.cost_micro = "completed", debit
    gen.prompt_tokens, gen.completion_tokens, gen.usage_estimated = prompt_tokens, completion_tokens, estimated
    gen.completed_at = utcnow()
    db.commit()
    return gen


def settle_generation_flat(db: Session, generation_id: uuid.UUID, *, cost_micro: int) -> Generation | None:
    """Règlement d'un tarif forfaitaire (image/vidéo) : libère la réservation puis débite le forfait."""
    locked = _locked_running(db, generation_id)
    if locked is None:
        return None
    gen, wallet = locked
    if gen.reserved_micro > 0:
        wallet.reserved_micro -= gen.reserved_micro
        _entry(db, wallet, "release", gen.reserved_micro, key=f"gen:{gen.id}:release", ref_type="generation",
               ref_id=str(gen.id), description=f"Libération {gen.model_slug}")
    debit = min(cost_micro, wallet.balance_micro - wallet.reserved_micro)
    if debit > 0:
        wallet.balance_micro -= debit
        _entry(db, wallet, "debit", debit, key=f"gen:{gen.id}:debit", ref_type="generation", ref_id=str(gen.id),
               description=f"Utilisation {gen.model_slug}")
    db.add(UsageRecord(
        generation_id=gen.id, user_id=gen.user_id, model_slug=gen.model_slug, category=gen.category,
        prompt_tokens=0, completion_tokens=0, input_price_per_1k_micro=0, output_price_per_1k_micro=0,
        cost_micro=debit, uncollected_micro=cost_micro - debit))
    gen.status, gen.cost_micro, gen.completed_at = "completed", debit, utcnow()
    db.commit()
    return gen


def fail_generation(db: Session, generation_id: uuid.UUID, error_code: str) -> Generation | None:
    """Échec : toute la réservation est libérée, rien n'est débité."""
    locked = _locked_running(db, generation_id)
    if locked is None:
        return None
    gen, wallet = locked
    if gen.reserved_micro > 0:
        wallet.reserved_micro -= gen.reserved_micro
        _entry(db, wallet, "release", gen.reserved_micro, key=f"gen:{gen.id}:release", ref_type="generation",
               ref_id=str(gen.id), description=f"Annulation {gen.model_slug} ({error_code})")
    gen.status, gen.cost_micro, gen.error_code, gen.completed_at = "failed", 0, error_code[:64], utcnow()
    db.commit()
    return gen


def refund_generation(db: Session, generation_id: uuid.UUID) -> tuple[WalletLedger, bool]:
    """Rembourse le montant réellement débité d'une génération terminée. Un seul remboursement possible :
    la clé d'idempotence est dérivée de la génération, un second appel renvoie le premier (replayed=True)."""
    gen = db.get(Generation, generation_id)
    if gen is None:
        raise NotFoundError("Génération introuvable.")
    if gen.status != "completed" or not gen.cost_micro:
        raise AppError("Aucun montant débité à rembourser pour cette génération.", code="nothing_to_refund")
    return credit(db, gen.user_id, gen.cost_micro, idempotency_key=f"gen:{gen.id}:refund",
                  description=f"Remboursement {gen.model_slug}", entry_type="refund", ref_type="generation",
                  ref_id=str(gen.id))


def release_stale_generations(db: Session, max_age_minutes: int = 30) -> int:
    """Filet de sécurité : libère les réservations de générations « running » abandonnées (crash, coupure)."""
    from datetime import timedelta

    limit = utcnow() - timedelta(minutes=max_age_minutes)
    ids = list(db.scalars(select(Generation.id).where(Generation.status == "running", Generation.created_at < limit)))
    for gid in ids:
        fail_generation(db, gid, "timeout")
    return len(ids)
