"""JurisPath web application. Run with: uvicorn app.main:app"""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException

from app.config import BASE_DIR, get_settings
from app.db import SessionLocal, init_db
from app.routers import admin, advocates, auth, cases, court, memory, pages, saath, sos, space, tools
from app.services import reminders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("jurispath")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    admin.ensure_admin()
    stop = threading.Event()
    threading.Thread(target=reminders.run_forever, args=(stop,), daemon=True, name="reminders").start()
    on = [name for name, flag in (("AI", settings.openrouter_api_key), ("voice", settings.sarvam_api_key), ("email", settings.email_enabled)) if flag]
    log.info("JurisPath is ready (%s). Optional services on: %s", "production" if settings.is_production else "development", ", ".join(on) or "none")
    if settings.is_production and settings.resolved_database_url.startswith("sqlite"):
        log.warning("Using SQLite in production. Data will be lost on redeploy unless DATA_DIR is on a persistent volume. Set DATABASE_URL to use Postgres.")
    if settings.is_production and not settings.support_email:
        log.warning("SUPPORT_EMAIL is not set. Indian data protection law expects a contact address on the privacy page.")
    if settings.is_production and settings.saath_enabled and not settings.email_enabled:
        log.warning("Saath is on but email is off, so nobody's address is checked before they are matched. Set up email, or set SAATH_ENABLED=false.")
    if settings.is_production and "localhost" in settings.app_url:
        log.warning("APP_URL still points to localhost. Links in emails and shared cases will not work.")
    yield
    stop.set()


app = FastAPI(title="JurisPath", lifespan=lifespan, docs_url=None if settings.is_production else "/api/docs", redoc_url=None, openapi_url=None if settings.is_production else "/api/openapi.json")

CSP = ("default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self'; script-src 'self'; connect-src 'self'; font-src 'self'; "
       "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        site = request.headers.get("sec-fetch-site")
        same = origin is None or urlsplit(origin).netloc in (request.headers.get("host"), urlsplit(settings.app_url).netloc)
        if not same or site == "cross-site":
            return JSONResponse({"detail": "This request came from another site and was blocked."}, 403)
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > settings.max_upload_bytes + 1_000_000:
            return JSONResponse({"detail": f"That upload is larger than {settings.max_upload_mb} MB."}, 413)
        if "chunked" in request.headers.get("transfer-encoding", ""):
            return JSONResponse({"detail": "Please send the full length of the request."}, 411)
    response = await call_next(request)
    path = request.url.path
    headers = response.headers
    headers["Content-Security-Policy"] = CSP
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "same-origin"
    headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=(self), payment=()"
    headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if settings.is_production:
        headers["Strict-Transport-Security"] = "max-age=31536000"
    if path.startswith("/api/"):
        headers.setdefault("Cache-Control", "no-store")
    elif path.startswith("/static/"):
        headers["Cache-Control"] = "public, max-age=2592000" if path.startswith(("/static/fonts/", "/static/img/", "/static/video/")) else "no-cache"
    return response


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/") or request.method not in ("GET", "HEAD"):
        return JSONResponse({"detail": exc.detail}, exc.status_code, headers=exc.headers)
    return pages.render(request, "error", "Page not found" if exc.status_code == 404 else "Something went wrong", "", status=exc.status_code, code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = str(first["loc"][-1]).replace("_", " ") if first.get("loc") else "form"
    # The offending value is left out, so passwords and stories are never echoed back or logged.
    return JSONResponse({"detail": f"Please check “{field}”: {first['msg'].removeprefix('Value error, ')}.", "field": str(first["loc"][-1]) if first.get("loc") else ""}, 422)


@app.exception_handler(Exception)
async def crash(_request: Request, exc: Exception):
    log.exception("Unhandled error", exc_info=exc)
    return JSONResponse({"detail": "Something went wrong on our side. Your saved work is safe. Please try again."}, 500)


@app.get("/health", include_in_schema=False)
def healthcheck():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


for module in (auth, cases, saath, tools, memory, court, advocates, sos, space, admin, pages):
    app.include_router(module.router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
