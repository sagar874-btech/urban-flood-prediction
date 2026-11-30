from __future__ import annotations
import time
import hashlib
from sqlalchemy import delete
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import jwt
from ..core.security import decode_token
from ..db.session import get_db
from ..models.entities import AuditLog, User, RevokedToken, RateLimitWindow

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

def current_user_optional(token: str | None = Depends(oauth2), db: Session = Depends(get_db)) -> User | None:
    if not token:
        return None
    try:
        payload = decode_token(token)
        uid = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    if db.get(RevokedToken, hashlib.sha256(token.encode()).hexdigest()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session revoked")
    user = db.get(User, uid)
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown or inactive user")
    return user

def current_user(user: User | None = Depends(current_user_optional)) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required",
                            headers={"WWW-Authenticate": "Bearer"})
    return user

def require_roles(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role.name not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return user
    return dep

def rate_limit(max_calls: int, per_seconds: int):
    """Database-backed fixed-window limit, shared by SQLite/PostgreSQL workers.
    Uses only the server-observed client IP; configure trusted reverse proxies separately.
    """
    def dep(request: Request, db: Session = Depends(get_db)):
        peer = request.client.host if request.client else 'anon'
        key = hashlib.sha256(f'{peer}:{request.method}:{request.url.path}:{max_calls}:{per_seconds}'.encode()).hexdigest()
        now = int(time.time()); window = now - now % per_seconds
        if db.bind.dialect.name == 'sqlite':
            from sqlalchemy.dialects.sqlite import insert
        elif db.bind.dialect.name == 'postgresql':
            from sqlalchemy.dialects.postgresql import insert
        else:
            raise HTTPException(503, 'Rate limiter database unsupported')
        table = RateLimitWindow.__table__
        stmt = insert(table).values(key=key, window_start=window, expires_at=window+per_seconds, count=1)
        stmt = stmt.on_conflict_do_update(index_elements=['key','window_start'], set_={'count':table.c.count+1}).returning(table.c.count)
        count = db.execute(stmt).scalar_one(); db.commit()
        if count > max_calls:
            raise HTTPException(429, 'Rate limit exceeded', headers={'Retry-After':str(window+per_seconds-now)})
    return dep

def audit(db: Session, user: User | None, action: str, entity: str, entity_id=None, detail=None):
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity=entity,
                    entity_id=str(entity_id) if entity_id is not None else None, detail=detail)); db.commit()

def paginate(q, page: int, size: int):
    total = q.count()
    return total, q.offset((page - 1) * size).limit(size).all()
