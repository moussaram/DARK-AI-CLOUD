import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.routes import lab as lab_routes
from app.api.routes import account, auth, catalog, chat, health, keys, media, models, playground, wallet
from app.api.routes.admin import catalog as admin_catalog
from app.api.routes.admin import lab as admin_lab
from app.api.routes.admin import infrastructure as admin_infra
from app.api.routes.admin import model_manager as admin_manager
from app.api.routes.admin import models as admin_models
from app.api.routes.admin import pricing as admin_pricing
from app.api.routes.admin import providers as admin_providers
from app.api.routes.admin import resources as admin_resources
from app.api.routes.admin import users as admin_users
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if settings.app_env != "test":
            try:  # tâches interrompues par un arrêt précédent : à marquer « failed »
                from app.database.session import get_session_factory
                from app.services.model_manager import recover_interrupted

                with get_session_factory()() as db:
                    recover_interrupted(db)
                    from app.services.media_service import recover_interrupted as recover_media

                    recover_media(db)
            except Exception:  # noqa: BLE001
                logging.getLogger(__name__).warning("Récupération des tâches impossible (base indisponible ?)")
            try:  # premier administrateur (après migrations) ; n'empêche jamais le démarrage
                from app.database.session import get_session_factory
                from app.services.admin_bootstrap import bootstrap_admin

                with get_session_factory()() as db:
                    bootstrap_admin(db, settings)
            except Exception:  # noqa: BLE001
                logging.getLogger(__name__).warning("Bootstrap administrateur impossible (base non migrée ?)")
            if settings.catalog_auto_sync:  # fiches officielles : mise à jour en arrière-plan, au plus une fois par semaine
                import threading

                from app.database.session import get_session_factory
                from app.services.catalog_service import sync_all

                token = settings.hf_token
                threading.Thread(target=sync_all, args=(get_session_factory(), settings.hf_base_url, token, 7),
                                 daemon=True).start()
        yield

    app = FastAPI(
        title="DARK AI CLOUD API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    app.add_middleware(GZipMiddleware, minimum_size=1000)  # JSON du catalogue : très compressible, crucial sur mobile
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = f"req_{uuid.uuid4().hex}"
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(account.router)
    app.include_router(keys.router)
    app.include_router(models.router)
    app.include_router(catalog.router)
    app.include_router(admin_catalog.router)
    app.include_router(chat.router)
    app.include_router(playground.router)
    app.include_router(lab_routes.router)
    app.include_router(admin_lab.router)
    app.include_router(media.router)
    app.include_router(media.playground_router)
    app.include_router(admin_models.router)
    app.include_router(admin_infra.router)
    app.include_router(admin_manager.router)
    app.include_router(admin_pricing.router)
    app.include_router(admin_providers.router)
    app.include_router(admin_resources.router)
    app.include_router(admin_users.router)
    app.include_router(wallet.router)
    return app


app = create_app()
