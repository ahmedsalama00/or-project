from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.assistant import router as assistant_router
from app.api.v1.setup import router as setup_router
from app.api.v1.factories import router as factories_router
from app.api.v1.industries import router as industries_router
from app.api.v1.factory_data import router as factory_data_router
from app.api.v1.imports import router as imports_router
from app.api.v1.optimization_runs import router as runs_router
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.services import run_tools, assistant_service

APP_VERSION = "1.4.2"


def _create_tables():
    from app.db.session import Base, engine
    from app.models import factory, planning, runs, assistant  # noqa: F401  (registers every table on Base)
    Base.metadata.create_all(engine)


def create_app() -> FastAPI:
    api = FastAPI(
        title="Industrial Planning & Optimization API",
        version=APP_VERSION,
        description="The AI extracts, the backend validates, OR-Tools decides. Manager confirmation is required before every solve.",
    )
    api.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])
    register_error_handlers(api)

    if settings.API_TOKEN:
        @api.middleware("http")
        async def require_token(request: Request, call_next):
            """Shared-secret auth: every /api/v1 call needs `Authorization: Bearer <API_TOKEN>` (health and docs stay open)."""
            path = request.url.path
            if path.startswith("/api/v1") and request.method != "OPTIONS":
                auth = request.headers.get("authorization", "")
                if auth != f"Bearer {settings.API_TOKEN}":
                    return JSONResponse(status_code=401, content={"error": {"code": "UNAUTHORIZED", "message": "Missing or invalid API token", "details": [], "request_id": "-"}})
            return await call_next(request)

    if settings.is_sqlite or settings.AUTO_CREATE_TABLES:
        # Dev / single-container mode: create the tables directly. PostgreSQL deployments use `alembic upgrade head`.
        _create_tables()

    def health():
        return {"status": "ok", "version": APP_VERSION,
                "database": "sqlite" if settings.is_sqlite else "postgresql",
                "optimizer": {"model_version": run_tools.MODEL_VERSION, "ortools_available": run_tools.ORTOOLS_AVAILABLE},
                "ortools_available": run_tools.ORTOOLS_AVAILABLE,
                "ai": {"mode": assistant_service._mode(), "gemini_key_set": bool(settings.GEMINI_API_KEY)},
                "auth_required": bool(settings.API_TOKEN), "templates": list(run_tools.TEMPLATES)}

    def root():
        # The backend is an API; the UI lives on the frontend (port 3000). Send browsers to the interactive docs.
        return RedirectResponse(url="/docs")

    api.add_api_route("/", root, methods=["GET"], include_in_schema=False)
    api.add_api_route("/health", health, methods=["GET"], tags=["meta"])
    api.add_api_route("/api/v1/health", health, methods=["GET"], tags=["meta"])

    api.include_router(industries_router)
    api.include_router(factories_router)
    api.include_router(factory_data_router)
    api.include_router(imports_router)
    api.include_router(runs_router)
    api.include_router(assistant_router)
    api.include_router(setup_router)
    return api


app = create_app()
