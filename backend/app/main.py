import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text

from app.api import admin, auth, hackathons, me
from app.bootstrap import ensure_reference_data
from app.core.config import settings
from app.core.ratelimit import limiter
from app.db.session import SessionLocal
from app.scraper import purge_demo_data, run_scrape

logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hackradar")


def build_scrape_scheduler():
    """Background scheduler for the live scraper.

    The first run starts immediately (next_run_time=now) in a background thread,
    so the API is available right away while scraping happens. After that it
    runs again every SCRAPE_INTERVAL_HOURS (default 6).
    """
    from datetime import datetime, timezone

    from apscheduler.schedulers.background import BackgroundScheduler

    sched = BackgroundScheduler(timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1})
    sched.add_job(run_scrape, "interval", hours=settings.SCRAPE_INTERVAL_HOURS, id="live_scrape",
                  kwargs={"triggered_by": "scheduler"}, next_run_time=datetime.now(timezone.utc))
    return sched


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        ensure_reference_data(db)
        # Remove the old sample/demo hackathons. Only real scraped data from now on.
        purge_demo_data(db)
    scheduler = None
    if settings.ENABLE_SCHEDULER:
        from app.scheduler import build_scheduler
        scheduler = build_scheduler()
        scheduler.start()
        log.info("scheduler started")
    scrape_scheduler = None
    if settings.ENABLE_SCRAPER and settings.ENVIRONMENT != "test":
        scrape_scheduler = build_scrape_scheduler()
        scrape_scheduler.start()
        log.info("live scraper started: runs now, then every %sh", settings.SCRAPE_INTERVAL_HOURS)
    yield
    if scheduler:
        scheduler.shutdown(wait=False)
    if scrape_scheduler:
        scrape_scheduler.shutdown(wait=False)


app = FastAPI(
    title=settings.APP_NAME, version="1.0.0", lifespan=lifespan,
    description="HackRadar — Never Miss a Hackathon. Interactive docs at /docs.",
    docs_url="/docs", redoc_url="/redoc",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def request_log(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error rid=%s %s %s", rid, request.method, request.url.path)
        return JSONResponse({"detail": "Internal server error", "request_id": rid}, status_code=500)
    ms = (time.perf_counter() - t0) * 1000
    response.headers["X-Request-ID"] = rid
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    log.info("%s %s %s %.1fms rid=%s", request.method, request.url.path, response.status_code, ms, rid)
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(p) for p in e["loc"][1:]) or str(e["loc"][0]), "message": e["msg"]}
              for e in exc.errors()]
    return JSONResponse({"detail": "Validation failed", "errors": errors}, status_code=422)


app.include_router(auth.router)
app.include_router(hackathons.router)
app.include_router(me.router)
app.include_router(admin.router)


@app.get("/api/health", tags=["meta"])
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/api/scrape/refresh", tags=["scraper"])
@limiter.limit("3/minute")
def scrape_refresh(request: Request):
    """Manually scrape Devfolio, Unstop and Devpost right now.

    Takes ~10-40 seconds. Returns how many hackathons were added / updated per
    source. If a site fails, its error is listed and its old data is kept.
    """
    return run_scrape(triggered_by="manual")


@app.get("/", include_in_schema=False)
def root():
    return {"name": "HackRadar API", "docs": "/docs"}
