import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.ai.providers import provider_status
from app.api.routes import auth, chat, cycles, google, health, logs
from app.api.routes import settings as settings_routes
from app.config import get_settings
from app.infrastructure.bootstrap import bootstrap_database

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("flowsaathi.api")


def validate_production_settings() -> None:
    problems = []
    if settings.jwt_secret_key.startswith("development-"):
        problems.append("JWT_SECRET_KEY must be set to a long random value")
    if not settings.field_encryption_key:
        problems.append("FIELD_ENCRYPTION_KEY must be set (encrypts messages and notes at rest)")
    if settings.llm_provider != "disabled" and not provider_status(settings)[0]:
        problems.append(provider_status(settings)[1])
    if problems:
        raise RuntimeError("Invalid production configuration: " + "; ".join(problems))


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_production:
        validate_production_settings()
    if settings.environment != "test":
        await bootstrap_database(settings)
    configured, reason = provider_status(settings)
    if not configured:
        logger.warning("AI assistant is NOT configured: %s", reason)
    if configured and settings.preload_retriever and settings.environment != "test":
        from app.ai.retrieval import get_retriever

        async def warm_up() -> None:
            try:
                stats = await asyncio.to_thread(lambda: get_retriever().ensure_index())
                logger.info("Retriever warm-up complete: %s", stats)
            except Exception:
                logger.exception("Retriever warm-up failed (it will be retried on first chat)")

        asyncio.create_task(warm_up())
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("request_failed request_id=%s path=%s", request_id, request.url.path)
        response = JSONResponse(status_code=500, content={"detail": "An unexpected error occurred."})
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = CSP
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"  # health data must never be cached
    logger.info(
        "request_complete request_id=%s method=%s path=%s status=%s duration_ms=%d",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        (time.perf_counter() - started) * 1000,
    )
    return response


app.include_router(health.router)
for router in (auth.router, google.router, chat.router, cycles.router, logs.router, settings_routes.router):
    app.include_router(router, prefix=settings.api_v1_prefix)

# The single-page frontend is served from the same origin as the API (no CORS, cookies just work).
if Path(settings.frontend_dir).is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
else:
    logger.warning("Frontend directory %s not found; serving the API only.", settings.frontend_dir)
