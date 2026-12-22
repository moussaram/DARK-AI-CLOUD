from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ServiceUnavailableError
from app.core.money import from_micro, to_micro
from app.database.models import Model, PricingRule, User
from app.schemas.billing import PricingEntryOut, PricingIn, PricingOut
from app.services import audit_service
from app.services.billing_service import Rate
from app.services.model_registry import get_model, list_models


def _micro(value) -> int | None:
    return None if value is None else to_micro(value)


def rule_for(db: Session, model_id) -> PricingRule | None:
    return db.scalar(select(PricingRule).where(PricingRule.model_id == model_id))


def active_rate(db: Session, model: Model) -> Rate:
    """Tarif texte/code du modèle. Sans tarif actif, le modèle n'est pas facturable donc pas utilisable."""
    rule = rule_for(db, model.id)
    if rule is None or not rule.is_active or rule.input_per_1k_micro is None or rule.output_per_1k_micro is None:
        raise ServiceUnavailableError(f"Aucun tarif n'est configuré pour le modèle « {model.slug} ».",
                                      code="pricing_not_configured")
    return Rate(rule.input_per_1k_micro, rule.output_per_1k_micro)


def unit_price_micro(db: Session, model: Model) -> int:
    """Prix forfaitaire par image ou par vidéo. Sans tarif actif, le modèle n'est pas utilisable."""
    rule = rule_for(db, model.id)
    price = None if rule is None or not rule.is_active else (
        rule.per_image_micro if model.category == "image" else rule.per_video_micro)
    if price is None:
        raise ServiceUnavailableError(f"Aucun tarif n'est configuré pour le modèle « {model.slug} ».",
                                      code="pricing_not_configured")
    return price


def to_out(rule: PricingRule | None) -> PricingOut | None:
    if rule is None or not rule.is_active:
        return None
    f = lambda v: None if v is None else from_micro(v)  # noqa: E731
    return PricingOut(input_per_1k_tokens=f(rule.input_per_1k_micro), output_per_1k_tokens=f(rule.output_per_1k_micro),
                      per_image=f(rule.per_image_micro), per_video=f(rule.per_video_micro))


def list_entries(db: Session) -> list[PricingEntryOut]:
    rules = {r.model_id: r for r in db.scalars(select(PricingRule))}
    return [PricingEntryOut(model_id=m.slug, model_name=m.name, category=m.category, pricing=to_out(rules.get(m.id)))
            for m in list_models(db)]


def set_pricing(db: Session, actor: User, slug: str, data: PricingIn) -> PricingEntryOut:
    model = get_model(db, slug)
    if model.category in ("text", "code") and (data.input_per_1k_tokens is None) != (data.output_per_1k_tokens is None):
        raise AppError("Renseignez à la fois le prix d'entrée et de sortie.", code="invalid_pricing", status_code=422)
    rule = rule_for(db, model.id) or PricingRule(model_id=model.id)
    rule.input_per_1k_micro = _micro(data.input_per_1k_tokens)
    rule.output_per_1k_micro = _micro(data.output_per_1k_tokens)
    rule.per_image_micro = _micro(data.per_image)
    rule.per_video_micro = _micro(data.per_video)
    rule.is_active = data.is_active
    db.add(rule)
    audit_service.record(db, "pricing.update", actor_id=actor.id, target_type="model", target_id=slug,
                         details={"input_per_1k_micro": rule.input_per_1k_micro,
                                  "output_per_1k_micro": rule.output_per_1k_micro, "active": rule.is_active})
    db.commit()
    return PricingEntryOut(model_id=model.slug, model_name=model.name, category=model.category, pricing=to_out(rule))
