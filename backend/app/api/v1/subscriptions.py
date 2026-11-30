import secrets
from datetime import datetime, timezone, timedelta
from html import escape
from fastapi import APIRouter, Depends, HTTPException, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from ...core.config import get_settings
from ...db.session import get_db
from ...models.entities import AlertSubscription, Location
from ...schemas.schemas import SubscribeIn
from ...services import notification_service
from ..dependencies import rate_limit

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])
_page = lambda m: HTMLResponse(f"<html><body style='font-family:sans-serif;background:#031B1B;color:#E7FFF9;padding:3rem'><h2>FLOODWATCH AI</h2><p>{m}</p></body></html>")

@router.post("", status_code=202, dependencies=[Depends(rate_limit(5, 3600))])
def subscribe(body: SubscribeIn, db: Session = Depends(get_db)):
    """Always answers the same way so the endpoint cannot be used to discover who is subscribed."""
    s = get_settings()
    if body.location_id is not None and not db.get(Location, body.location_id): raise HTTPException(422, "Unknown area")
    sub = db.query(AlertSubscription).filter_by(email=body.email.lower(), location_id=body.location_id).first()
    if not sub:
        sub = AlertSubscription(email=body.email.lower(), location_id=body.location_id, min_severity=body.min_severity,
                                token=secrets.token_urlsafe(24), confirmed=False)  # no SMTP -> nothing can be sent anyway
        db.add(sub); db.commit()
    if not sub.confirmed:
        sub.token = secrets.token_urlsafe(24)
        sub.created_at = datetime.now(timezone.utc)
        sub.min_severity = body.min_severity
        db.commit()
        if s.smtp_configured:
            link = f"{s.public_base_url.rstrip('/')}/api/v1/subscriptions/confirm?token={sub.token}"
            notification_service.send_plain(sub.email, "Confirm your FLOODWATCH AI alerts",
                f"Confirm your subscription to flood-risk alerts:\n{link}\n\nIgnore this email if it wasn't you.")
    return {"status": "pending_confirmation" if s.smtp_configured else "saved",
            "message": "If the address is valid, you'll receive a confirmation email." if s.smtp_configured
                       else "Saved. Email delivery is not configured on this server yet, so no emails will be sent."}

def _form(action: str, token: str):
    return HTMLResponse(f"<html><body><h2>FLOODWATCH AI</h2><form method='post' action='{action}'><input type='hidden' name='token' value='{escape(token, quote=True)}'><button type='submit'>{'Confirm subscription' if action == 'confirm' else 'Unsubscribe'}</button></form></body></html>", headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

@router.get("/confirm", response_class=HTMLResponse)
def confirm_page(token: str):
    return _form('confirm', token)

@router.post("/confirm", response_class=HTMLResponse)
def confirm(token: str = Form(...), db: Session = Depends(get_db)):
    sub = db.query(AlertSubscription).filter_by(token=token).first()
    if not sub: return _page("This link is invalid or has expired.")
    if not sub.confirmed:
        created = sub.created_at.replace(tzinfo=sub.created_at.tzinfo or timezone.utc)
        if datetime.now(timezone.utc) - created > timedelta(hours=24): return _page("This link has expired. Subscribe again to request another.")
        sub.confirmed = True; db.commit()
    return _page("Subscription confirmed. You will receive alerts for your chosen area.")

@router.get("/unsubscribe", response_class=HTMLResponse)
def unsubscribe_page(token: str):
    return _form('unsubscribe', token)

@router.post("/unsubscribe", response_class=HTMLResponse)
def unsubscribe(token: str = Form(...), db: Session = Depends(get_db)):
    sub = db.query(AlertSubscription).filter_by(token=token).first()
    if sub: db.delete(sub); db.commit()
    return _page("You have been unsubscribed.")
