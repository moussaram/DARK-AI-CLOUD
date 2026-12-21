from collections import defaultdict
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.money import from_micro
from app.core.time import as_utc, utcnow
from app.database.models import Generation, UsageRecord, User, WalletLedger
from app.schemas.billing import (ByCategoryOut, ByModelOut, MonthlyOut, RecentRequestOut, TransactionOut, UsageOut,
                                 UsagePointOut, UsageSummaryOut, WalletOut)
from app.services.billing_service import get_wallet

_VISIBLE = ("credit", "debit", "refund")  # réservations et libérations sont internes


def wallet_out(db: Session, user: User) -> WalletOut:
    w = get_wallet(db, user.id)
    db.commit()
    return WalletOut(balance=from_micro(w.balance_micro - w.reserved_micro), pending=from_micro(w.reserved_micro))


def list_transactions(db: Session, user: User, limit: int, offset: int) -> list[TransactionOut]:
    rows = db.scalars(select(WalletLedger).where(WalletLedger.user_id == user.id, WalletLedger.entry_type.in_(_VISIBLE))
                      .order_by(WalletLedger.created_at.desc(), WalletLedger.id).limit(limit).offset(offset))
    return [TransactionOut(id=r.id, date=r.created_at, type=r.entry_type, amount=from_micro(r.amount_micro),
                           detail=r.description) for r in rows]


def recent_requests(db: Session, user: User, limit: int) -> list[RecentRequestOut]:
    rows = db.scalars(select(Generation).where(Generation.user_id == user.id, Generation.status != "running")
                      .order_by(Generation.created_at.desc()).limit(limit))
    out = []
    for g in rows:
        tokens = (g.prompt_tokens or 0) + (g.completion_tokens or 0) if g.prompt_tokens is not None else None
        out.append(RecentRequestOut(id=g.id, date=g.created_at, model=g.model_slug, category=g.category, tokens=tokens,
                                    cost=from_micro(g.cost_micro), status="success" if g.status == "completed" else "error"))
    return out


def usage_summary(db: Session, user: User, days: int) -> UsageOut:
    now = utcnow()
    start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    records = list(db.scalars(select(UsageRecord).where(UsageRecord.user_id == user.id, UsageRecord.created_at >= start)))

    per_day: dict[str, dict] = {}
    for i in range(days):
        day = (start + timedelta(days=i)).date().isoformat()
        per_day[day] = {"cost": 0, "requests": 0, "tokens": 0}
    by_model: dict[tuple[str, str], int] = defaultdict(int)
    by_cat: dict[str, int] = defaultdict(int)
    for r in records:
        d = per_day[as_utc(r.created_at).date().isoformat()]
        d["cost"] += r.cost_micro
        d["requests"] += 1
        d["tokens"] += r.prompt_tokens + r.completion_tokens
        by_model[(r.model_slug, r.category)] += 1
        by_cat[r.category] += 1

    series = [UsagePointOut(date=day, cost=from_micro(v["cost"]), requests=v["requests"], tokens=v["tokens"],
                            images=0, videos=0) for day, v in per_day.items()]
    summary = UsageSummaryOut(total_cost=from_micro(sum(r.cost_micro for r in records)), total_requests=len(records),
                              total_tokens=sum(r.prompt_tokens + r.completion_tokens for r in records),
                              images=0, videos=0, models_used=len({r.model_slug for r in records}))

    month_start = (now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=150)).replace(day=1)
    monthly_rows = db.execute(select(UsageRecord.created_at, UsageRecord.cost_micro)
                              .where(UsageRecord.user_id == user.id, UsageRecord.created_at >= month_start)).all()
    months: dict[str, int] = defaultdict(int)
    for created, cost in monthly_rows:
        months[as_utc(created).strftime("%Y-%m")] += cost
    return UsageOut(
        series=series, summary=summary,
        by_model=[ByModelOut(model=m, category=c, requests=n) for (m, c), n in sorted(by_model.items())],
        by_category=[ByCategoryOut(category=c, value=n) for c, n in sorted(by_cat.items())],
        monthly=[MonthlyOut(month=k, cost=from_micro(v)) for k, v in sorted(months.items())],
    )


def request_counts(db: Session) -> dict:
    rows = db.execute(select(UsageRecord.user_id, func.count()).group_by(UsageRecord.user_id)).all()
    return {uid: n for uid, n in rows}
