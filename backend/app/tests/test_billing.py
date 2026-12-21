import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.money import to_micro
from app.database.models import Generation, Model, UsageRecord, User, Wallet, WalletLedger
from app.database.models.billing import Wallet as W
from app.services import auth_service, billing_service as billing
from app.services.billing_service import (IdempotencyConflictError, InsufficientCreditsError, Rate, compute_cost)
from app.core.exceptions import AppError

RATE = Rate(input_per_1k_micro=to_micro("0.1"), output_per_1k_micro=to_micro("0.3"))


@pytest.fixture
def user(db):
    u = auth_service.register_user(db, name="Ram", email="ram@example.com", password="motdepasse1")
    billing.credit(db, u.id, to_micro(10), idempotency_key="seed", description="seed")
    db.commit()
    return u


@pytest.fixture
def model(db):
    from app.services import model_registry as svc
    svc.sync_engines(db)
    m = Model(slug="dark-code-01", name="x", category="code", engine_key="ollama", status="available", is_public=True,
              source_provider="ollama", source_repo="q:1")
    db.add(m)
    db.commit()
    return m


def begin(db, user, model, reserve, key=None):
    return billing.begin_generation(db, user_id=user.id, api_key_id=None, model_id=model.id, model_slug=model.slug,
                                    category="code", request_id="req_x", is_stream=False, reserve_micro=reserve,
                                    idempotency_key=key)


def wallet(db, user):
    db.expire_all()
    return db.scalar(select(Wallet).where(Wallet.user_id == user.id))


def test_cost_formula_and_rounding_up():
    assert compute_cost(RATE, 1000, 1000).micro == 100_000 + 300_000
    assert compute_cost(RATE, 1, 0).micro == 100  # 0,1 cr / 1000 tokens = 100 µcr, arrondi au supérieur
    assert compute_cost(RATE, 0, 0).micro == 0


def test_credit_is_idempotent(db, user):
    _, replayed = billing.credit(db, user.id, to_micro(5), idempotency_key="k-1", description="a")
    _, replayed2 = billing.credit(db, user.id, to_micro(5), idempotency_key="k-1", description="a")
    db.commit()
    assert (replayed, replayed2) == (False, True)
    assert wallet(db, user).balance_micro == to_micro(15)
    with pytest.raises(IdempotencyConflictError):
        billing.credit(db, user.id, to_micro(6), idempotency_key="k-1", description="a")
    with pytest.raises(AppError):
        billing.credit(db, user.id, 0, idempotency_key="k-2", description="a")


def test_reserve_blocks_funds_and_insufficient_is_rejected_cleanly(db, user, model):
    gen = begin(db, user, model, to_micro(4))
    w = wallet(db, user)
    assert (w.balance_micro, w.reserved_micro) == (to_micro(10), to_micro(4))
    with pytest.raises(InsufficientCreditsError):
        begin(db, user, model, to_micro(7))  # 6 disponibles seulement
    assert db.query(Generation).count() == 1  # aucune génération fantôme
    assert wallet(db, user).reserved_micro == to_micro(4)
    assert gen.status == "running"


def test_settle_debits_actual_cost_and_releases_the_rest(db, user, model):
    gen = begin(db, user, model, to_micro(1))
    billing.settle_generation(db, gen.id, rule=RATE, prompt_tokens=12, completion_tokens=5, estimated=False)
    w = wallet(db, user)
    assert w.reserved_micro == 0 and w.balance_micro == to_micro(10) - 2700
    g = db.get(Generation, gen.id)
    assert (g.status, g.cost_micro, g.usage_estimated) == ("completed", 2700, False)
    rec = db.scalar(select(UsageRecord))
    assert (rec.prompt_tokens, rec.completion_tokens, rec.cost_micro, rec.uncollected_micro) == (12, 5, 2700, 0)
    assert rec.input_price_per_1k_micro == RATE.input_per_1k_micro  # tarif figé dans l'enregistrement
    types = [e.entry_type for e in db.scalars(select(WalletLedger).order_by(WalletLedger.created_at))]
    assert types == ["credit", "reserve", "release", "debit"]


def test_settle_twice_does_not_double_debit(db, user, model):
    gen = begin(db, user, model, to_micro(1))
    billing.settle_generation(db, gen.id, rule=RATE, prompt_tokens=12, completion_tokens=5, estimated=False)
    assert billing.settle_generation(db, gen.id, rule=RATE, prompt_tokens=12, completion_tokens=5, estimated=False) is None
    assert wallet(db, user).balance_micro == to_micro(10) - 2700
    assert db.query(UsageRecord).count() == 1


def test_failure_releases_everything_and_is_idempotent(db, user, model):
    gen = begin(db, user, model, to_micro(3))
    billing.fail_generation(db, gen.id, "engine_unavailable")
    assert billing.fail_generation(db, gen.id, "again") is None
    w = wallet(db, user)
    assert (w.balance_micro, w.reserved_micro) == (to_micro(10), 0)
    g = db.get(Generation, gen.id)
    assert (g.status, g.cost_micro, g.error_code) == ("failed", 0, "engine_unavailable")
    assert billing.settle_generation(db, gen.id, rule=RATE, prompt_tokens=1, completion_tokens=1, estimated=True) is None


def test_actual_cost_above_balance_is_capped_and_tracked(db, user, model):
    gen = begin(db, user, model, to_micro(10))
    expensive = Rate(to_micro("1000"), to_micro("1000"))
    billing.settle_generation(db, gen.id, rule=expensive, prompt_tokens=1000, completion_tokens=1000, estimated=False)
    w = wallet(db, user)
    assert w.balance_micro == 0 and w.reserved_micro == 0  # jamais négatif
    rec = db.scalar(select(UsageRecord))
    assert rec.cost_micro == to_micro(10) and rec.uncollected_micro == to_micro(1990)


def test_refund_only_once(db, user, model):
    gen = begin(db, user, model, to_micro(1))
    billing.settle_generation(db, gen.id, rule=RATE, prompt_tokens=12, completion_tokens=5, estimated=False)
    _, replayed = billing.refund_generation(db, gen.id)
    _, replayed2 = billing.refund_generation(db, gen.id)
    db.commit()
    assert (replayed, replayed2) == (False, True)
    assert wallet(db, user).balance_micro == to_micro(10)  # remboursé une seule fois
    failed = begin(db, user, model, to_micro(1))
    billing.fail_generation(db, failed.id, "x")
    with pytest.raises(AppError):
        billing.refund_generation(db, failed.id)  # rien n'a été débité


def test_generation_idempotency_key(db, user, model):
    begin(db, user, model, 0, key="idem-12345")
    with pytest.raises(IdempotencyConflictError):
        begin(db, user, model, 0, key="idem-12345")
    assert db.query(Generation).count() == 1


def test_ledger_replays_to_wallet_state(db, user, model):
    g1, g2 = begin(db, user, model, to_micro(1)), begin(db, user, model, to_micro(2))
    billing.settle_generation(db, g1.id, rule=RATE, prompt_tokens=500, completion_tokens=500, estimated=False)
    billing.fail_generation(db, g2.id, "x")
    billing.refund_generation(db, g1.id)
    begin(db, user, model, to_micro(1))  # réservation en cours
    db.commit()
    entries = list(db.scalars(select(WalletLedger)))
    total = sum(e.amount_micro for e in entries if e.entry_type in ("credit", "refund")) - sum(
        e.amount_micro for e in entries if e.entry_type == "debit")
    reserved = sum(e.amount_micro for e in entries if e.entry_type == "reserve") - sum(
        e.amount_micro for e in entries if e.entry_type == "release")
    w = wallet(db, user)
    assert (w.balance_micro, w.reserved_micro) == (total, reserved)


def test_database_refuses_inconsistent_wallet(db, user):
    with pytest.raises(IntegrityError):
        db.execute(update(W).where(W.user_id == user.id).values(reserved_micro=to_micro(11)))
        db.flush()
    db.rollback()
    with pytest.raises(IntegrityError):
        db.execute(update(W).where(W.user_id == user.id).values(balance_micro=-1))
        db.flush()


def test_release_stale_generations(db, user, model):
    from datetime import timedelta
    from app.core.time import utcnow
    gen = begin(db, user, model, to_micro(2))
    gen.created_at = utcnow() - timedelta(hours=2)
    db.commit()
    assert billing.release_stale_generations(db) == 1
    assert wallet(db, user).reserved_micro == 0 and db.get(Generation, gen.id).error_code == "timeout"
