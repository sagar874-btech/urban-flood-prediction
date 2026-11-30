from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ...core.security import create_token, hash_password, verify_password, decode_token
from ...db.session import get_db
from ...models.entities import Role, User, RevokedToken
from ...schemas.schemas import LoginIn, RegisterIn, TokenOut
from ..dependencies import rate_limit, current_user, oauth2

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=TokenOut, status_code=201, dependencies=[Depends(rate_limit(5, 60))])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=body.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    role = db.query(Role).filter_by(name="citizen").one()
    u = User(email=body.email.lower(), display_name=body.display_name, password_hash=hash_password(body.password), role_id=role.id)
    db.add(u); db.commit(); db.refresh(u)
    return TokenOut(access_token=create_token(str(u.id), "citizen"), role="citizen")

@router.post("/login", response_model=TokenOut, dependencies=[Depends(rate_limit(10, 60))])
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter_by(email=body.email.lower()).first()
    if not u or not u.is_active or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return TokenOut(access_token=create_token(str(u.id), u.role.name), role=u.role.name)


@router.get('/me')
def me(user: User = Depends(current_user)):
    return {'role':user.role.name, 'display_name':user.display_name}

@router.post('/logout')
def logout(token: str = Depends(oauth2), user: User = Depends(current_user), db: Session = Depends(get_db)):
    import hashlib
    from datetime import datetime, timezone
    key=hashlib.sha256(token.encode()).hexdigest()
    db.merge(RevokedToken(token_hash=key, expires_at=datetime.fromtimestamp(decode_token(token)['exp'],timezone.utc)))
    db.commit()
    return {'status':'logged_out'}
