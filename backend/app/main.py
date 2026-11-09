"""FastAPI entry point.  Run from backend/:  uvicorn app.main:app --reload"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auth, invoices, stats, users
from .auth.security import hash_password
from .config import DEV_JWT_SECRET, settings
from .db import database as db
from .services import runner

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")


def ensure_first_admin() -> None:
    """Create the first admin from .env when the database has no users yet."""
    if db.count_users() > 0:
        return
    if not (settings.admin_email and settings.admin_password):
        log.warning("No users exist. Set ADMIN_EMAIL and ADMIN_PASSWORD in .env to create the first admin.")
        return
    db.create_user(settings.admin_name, settings.admin_email, hash_password(settings.admin_password), role="admin")
    log.info("Created first admin account %s", settings.admin_email)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_schema()
    ensure_first_admin()
    if settings.jwt_secret == DEV_JWT_SECRET:
        log.warning("JWT_SECRET is not set - using an insecure development secret.")
    runner.get_graph()  # creates LangGraph checkpoint tables on first run
    yield


app = FastAPI(title="Invoice Fraud Detection", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(invoices.router)
app.include_router(stats.router)


@app.get("/api/health")
def health() -> dict:
    db.fetch_one("SELECT 1")
    return {"status": "ok", "model": settings.model}
