"""LABLYTICS FastAPI application entrypoint."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.v1 import admin, auth, extraction, reports, results
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.safety import MEDICAL_DISCLAIMER
from app.db.base import Base
from app.db.seed import seed_initial_ml_model, seed_roles_and_catalog, seed_users_from_env
from app.db.session import SessionLocal, engine

configure_logging()
settings = get_settings()

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure schema exists for local SQLite dev; production uses `alembic upgrade head`.
    if settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        roles = seed_roles_and_catalog(db)
        seed_initial_ml_model(db)
        seed_users_from_env(db, roles, include_demo_history=True)
    finally:
        db.close()
    yield


app = FastAPI(
    title="LABLYTICS API",
    version="1.0.0",
    description=(
        "Lab Report Understanding & Tracking Platform API.\n\n"
        f"**IMPORTANT DISCLAIMER:** {MEDICAL_DISCLAIMER}"
    ),
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
    redoc_url=f"{settings.API_V1_PREFIX}/redoc",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": "LABLYTICS",
        "disclaimer": MEDICAL_DISCLAIMER,
    }


api_prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(extraction.router, prefix=api_prefix)
app.include_router(results.router, prefix=api_prefix)
app.include_router(admin.router, prefix=api_prefix)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected server error occurred.",
            "disclaimer": MEDICAL_DISCLAIMER,
        },
    )
