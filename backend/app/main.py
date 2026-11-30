from __future__ import annotations
import asyncio, logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .api.v1 import api_router
from .core.config import get_settings
from .core.logging import setup_logging
from .db import init_db
from .tasks import scheduler

setup_logging()
log = logging.getLogger("floodwatch")

@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    init_db.init(seed=True)
    tasks = [asyncio.create_task(scheduler.loop()), asyncio.create_task(scheduler.notification_loop())] if s.scheduler_enabled else []
    try:
        yield
    finally:
        for task in tasks: task.cancel()
        if tasks: await asyncio.gather(*tasks, return_exceptions=True)

app = FastAPI(title="FLOODWATCH AI API", version="0.1.0", lifespan=lifespan,
              description="GIS-integrated ML flood risk API. Model outputs trained on synthetic data are flagged `experimental`.")
s = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type"])
app.include_router(api_router)
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith(("/api/v1/auth", "/api/v1/subscriptions", "/api/v1/incidents")):
        response.headers["Cache-Control"] = "no-store"
    return response

@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("unhandled error")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
