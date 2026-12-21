"""Registre central des modèles : métadonnées, versions, fichiers déclarés et machine d'états."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError, NotFoundError
from app.database.models import Engine, Model, ModelFile, ModelVersion, User
from app.database.models.model_registry import CommercialUse, ModelStatus
from app.engines.registry import ENGINE_SPECS
from app.schemas.models import (AdminModelOut, FileCreate, ModelCreate, ModelUpdate, PublicModelOut, TechItem,
                                VersionCreate, VersionOut, validate_source)
from app.services import audit_service

S = ModelStatus

# États atteignables depuis chaque état. « available » n'est atteint que par un déploiement réellement
# vérifié (Phase 6) : aucune route n'autorise un administrateur à forcer ce statut.
TRANSITIONS: dict[S, set[S]] = {
    S.REGISTERED: {S.VERIFYING, S.DOWNLOADING},
    S.VERIFYING: {S.REGISTERED, S.DOWNLOADING, S.INSTALLED, S.FAILED},
    S.DOWNLOADING: {S.REGISTERED, S.INSTALLED, S.FAILED},
    S.INSTALLED: {S.VERIFYING, S.DEPLOYING, S.REGISTERED},
    S.DEPLOYING: {S.AVAILABLE, S.INSTALLED, S.FAILED},
    S.AVAILABLE: {S.STOPPED, S.FAILED},
    S.STOPPED: {S.DEPLOYING, S.INSTALLED},
    S.FAILED: {S.REGISTERED, S.VERIFYING, S.DOWNLOADING, S.DEPLOYING},
}
DELETABLE = {S.REGISTERED, S.FAILED}
SOURCE_EDITABLE = {S.REGISTERED, S.FAILED}

PUBLIC_STATUS = {
    S.AVAILABLE: "available",
    S.STOPPED: "maintenance",
    S.REGISTERED: "planned",
}  # tout le reste : "not_connected"

ENDPOINTS = {"text": "POST /v1/chat/completions", "code": "POST /v1/chat/completions",
             "image": "POST /v1/images/generations", "video": "POST /v1/videos/generations"}


class InvalidTransitionError(AppError):
    status_code = 409
    code = "invalid_status_transition"


def sync_engines(db: Session) -> None:
    existing = {e.key: e for e in db.scalars(select(Engine))}
    for spec in ENGINE_SPECS.values():
        row = existing.get(spec.key)
        if row is None:
            db.add(Engine(key=spec.key, name=spec.name, categories=list(spec.categories), is_enabled=True))
        else:
            row.name, row.categories = spec.name, list(spec.categories)
    db.flush()


def _load(db: Session, slug: str) -> Model:
    model = db.scalar(
        select(Model).where(Model.slug == slug).options(selectinload(Model.versions).selectinload(ModelVersion.files))
    )
    if model is None:
        raise NotFoundError("Modèle introuvable.")
    return model


def get_model(db: Session, slug: str) -> Model:
    return _load(db, slug)


def list_models(db: Session) -> list[Model]:
    stmt = select(Model).options(selectinload(Model.versions).selectinload(ModelVersion.files)).order_by(Model.created_at)
    return list(db.scalars(stmt))


def _check_publishable(license_name: str | None, commercial: str) -> None:
    if not license_name or commercial != CommercialUse.YES.value:
        raise AppError(
            "Publication refusée : la licence doit être renseignée et autoriser l'usage commercial.",
            code="license_not_commercial",
        )


def _version_from(data: VersionCreate) -> ModelVersion:
    return ModelVersion(**data.model_dump())


def create_model(db: Session, actor: User, data: ModelCreate) -> Model:
    sync_engines(db)
    if db.scalar(select(Model.id).where(Model.slug == data.slug)):
        raise AppError("Cet identifiant de modèle existe déjà.", code="model_slug_taken", status_code=409)
    model = Model(
        slug=data.slug, name=data.name, description=data.description, category=data.category.value,
        engine_key=data.engine, status=S.REGISTERED.value, is_public=False,
        source_provider=data.source_provider.value, source_repo=data.source_repo,
        license_name=data.license_name, license_url=data.license_url,
        license_commercial_use=data.license_commercial_use.value, provenance_notes=data.provenance_notes,
        capabilities=data.capabilities, features=data.features, use_cases=data.use_cases,
    )
    if data.version:
        model.versions.append(_version_from(data.version))
    db.add(model)
    db.flush()
    audit_service.record(db, "model.create", actor_id=actor.id, target_type="model", target_id=model.slug)
    db.commit()
    return _load(db, model.slug)


def update_model(db: Session, actor: User, slug: str, data: ModelUpdate) -> Model:
    model = _load(db, slug)
    changes = data.model_dump(exclude_unset=True)
    if "source_repo" in changes:
        if ModelStatus(model.status) not in SOURCE_EDITABLE:
            raise AppError("Le dépôt source ne peut être modifié que si le modèle n'est ni téléchargé ni déployé.",
                           code="source_locked", status_code=409)
        try:
            validate_source(model.source_provider, changes["source_repo"])
        except ValueError as exc:
            raise AppError(str(exc), code="invalid_source", status_code=422) from None
    for key, value in changes.items():
        if key == "license_commercial_use" and value is not None:
            value = value.value
        if key in {"name", "license_commercial_use", "is_public"} and value is None:
            continue  # ces champs ne peuvent pas être vidés
        setattr(model, key, value)
    if model.is_public:
        _check_publishable(model.license_name, model.license_commercial_use)
    audit_service.record(db, "model.update", actor_id=actor.id, target_type="model", target_id=slug,
                         details={"fields": sorted(changes)})
    db.commit()
    return _load(db, slug)


def delete_model(db: Session, actor: User, slug: str) -> None:
    model = _load(db, slug)
    if ModelStatus(model.status) not in DELETABLE:
        raise AppError("Suppression impossible : le modèle est installé, en cours de traitement ou disponible. "
                       "Arrêtez-le et supprimez ses fichiers via le Model Manager.",
                       code="model_not_deletable", status_code=409)
    db.delete(model)
    audit_service.record(db, "model.delete", actor_id=actor.id, target_type="model", target_id=slug)
    db.commit()


def add_version(db: Session, actor: User, slug: str, data: VersionCreate) -> Model:
    model = _load(db, slug)
    if any(v.version == data.version for v in model.versions):
        raise AppError("Cette version existe déjà.", code="version_exists", status_code=409)
    model.versions.append(_version_from(data))
    audit_service.record(db, "model.version_add", actor_id=actor.id, target_type="model", target_id=slug,
                         details={"version": data.version})
    db.commit()
    return _load(db, slug)


def add_file(db: Session, actor: User, slug: str, version: str, data: FileCreate) -> Model:
    model = _load(db, slug)
    target = next((v for v in model.versions if v.version == version), None)
    if target is None:
        raise NotFoundError("Version introuvable.")
    if any(f.path == data.path for f in target.files):
        raise AppError("Ce fichier est déjà déclaré.", code="file_exists", status_code=409)
    target.files.append(ModelFile(**data.model_dump()))
    audit_service.record(db, "model.file_declare", actor_id=actor.id, target_type="model", target_id=slug,
                         details={"version": version, "path": data.path})
    db.commit()
    return _load(db, slug)


def transition(db: Session, model: Model, new_status: ModelStatus) -> None:
    """Seul point d'entrée pour changer l'état d'un modèle (utilisé par le Model Manager)."""
    current = ModelStatus(model.status)
    if new_status not in TRANSITIONS[current]:
        raise InvalidTransitionError(f"Transition interdite : {current.value} → {new_status.value}.")
    model.status = new_status.value
    db.flush()


def to_admin(model: Model) -> AdminModelOut:
    return AdminModelOut(
        id=model.slug, name=model.name, description=model.description, category=model.category,
        engine=model.engine_key, status=model.status, is_public=model.is_public,
        source_provider=model.source_provider, source_repo=model.source_repo, license_name=model.license_name,
        license_url=model.license_url, license_commercial_use=model.license_commercial_use,
        provenance_notes=model.provenance_notes, capabilities=model.capabilities, features=model.features,
        use_cases=model.use_cases, versions=[VersionOut.model_validate(v) for v in model.versions], created_at=model.created_at, updated_at=model.updated_at,
    )


def to_public(model: Model, pricing: dict | None = None) -> PublicModelOut:
    latest = model.versions[-1] if model.versions else None
    engine_name = ENGINE_SPECS[model.engine_key].name if model.engine_key in ENGINE_SPECS else model.engine_key
    context = f"{latest.context_length:,} tokens".replace(",", " ") if latest and latest.context_length else "Non renseigné"
    return PublicModelOut(
        id=model.slug, name=model.name, category=model.category, description=model.description,
        capabilities=model.capabilities, features=model.features, use_cases=model.use_cases,
        status=PUBLIC_STATUS.get(ModelStatus(model.status), "not_connected"),
        tech=[TechItem(label="Endpoint", value=ENDPOINTS[model.category]),
              TechItem(label="Contexte", value=context), TechItem(label="Moteur", value=engine_name)],
        pricing=pricing,
    )


def list_public(db: Session) -> list[Model]:
    return [m for m in list_models(db) if m.is_public]


def get_public(db: Session, slug: str) -> Model:
    model = _load(db, slug)
    if not model.is_public:
        raise NotFoundError("Modèle introuvable.")
    return model
