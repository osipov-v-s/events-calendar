import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import Base, Database, create_database_engine
from app.features.auth import routes as auth
from app.features.events import files as event_files
from app.features.events import options, participation
from app.features.events import routes as events
from app.features.events.migration import upgrade_events
from app.features.journal import files as journal_files
from app.features.journal import routes as journal
from app.features.journal.migration import upgrade_journal
from app.features.notifications import routes as notifications
from app.features.notifications.daily import run_daily
from app.features.organization import routes as organization
from app.features.organization.migration import upgrade_organization
from app.features.organization.settings import get_organization
from app.features.push import routes as push
from app.features.push.queue import initialize_sender, run_worker
from app.features.reports import routes as reports
from app.features.users import routes as users
from app.features.users.migration import upgrade_users

logger = logging.getLogger("uvicorn.error")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = create_database_engine(settings)
        stop = asyncio.Event()
        worker = daily = None
        try:
            with engine.begin() as connection:
                if engine.dialect.name == "sqlite":
                    # Проверка схемы и изменение столбцов идут в одной транзакции.
                    connection.exec_driver_sql("BEGIN IMMEDIATE")
                Base.metadata.create_all(connection)
                upgrade_users(connection)
                upgrade_events(connection)
                upgrade_journal(connection)
                upgrade_organization(connection)
            app.state.sessions = sessionmaker(bind=engine, expire_on_commit=False)
            app.state.database = engine.dialect.name
            logger.info("База данных календаря: %s", app.state.database)
            app.state.password_hasher = PasswordHash.recommended()
            app.state.admin_password_hash = app.state.password_hasher.hash(
                settings.admin_password.get_secret_value()
            )
            app.state.push_enabled = app.state.database == "postgresql" and bool(
                settings.firebase_credentials_file
            )
            if app.state.push_enabled:
                sender = initialize_sender(settings.firebase_credentials_file)
                worker = asyncio.create_task(run_worker(app.state.sessions, sender, stop))
            elif settings.firebase_credentials_file:
                logger.warning("Мобильные push отключены в локальном режиме SQLite")
            daily = asyncio.create_task(run_daily(app.state, stop))
            yield
        finally:
            stop.set()
            try:
                if daily:
                    await daily
                if worker:
                    await worker
            finally:
                engine.dispose()

    app = FastAPI(
        title="Календарь мероприятий",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.push_enabled = False
    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    api = APIRouter(prefix="/api")

    @api.get("/health")
    def health(db: Database, request: Request):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": request.app.state.database}

    @api.get("/calendar/settings")
    def calendar_settings(request: Request, db: Database):
        return {
            "timezone": settings.calendar_timezone,
            "push_enabled": request.app.state.push_enabled,
            "organization": get_organization(db),
        }

    for feature in (
        auth,
        users,
        events,
        options,
        participation,
        event_files,
        journal,
        journal_files,
        notifications,
        reports,
        push,
        organization,
    ):
        api.include_router(feature.router)
    app.include_router(api)
    return app


app = create_app()
