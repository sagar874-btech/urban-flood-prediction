from __future__ import annotations
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from ..core.config import get_settings

_s = get_settings()
_kwargs = {"connect_args": {"check_same_thread": False}} if _s.is_sqlite else {"pool_pre_ping": True}
engine = create_engine(_s.database_url, **_kwargs)
if _s.is_sqlite:
    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
