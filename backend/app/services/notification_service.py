"""Email notifications (optional - the core app works without SMTP) and subscriber fan-out."""
from __future__ import annotations
import hashlib, logging, smtplib, time, ssl
from email.message import EmailMessage
from sqlalchemy import or_
from sqlalchemy.orm import Session
from ..core.config import get_settings
from ..models.entities import AlertDeliveryLog, AlertSubscription

log = logging.getLogger(__name__)
_last_sent: dict[str, float] = {}
MIN_INTERVAL_S = 60  # per-recipient rate limit
SEV = {"Moderate": 1, "High": 2, "Severe": 3}

def _smtp_send(to: str, subject: str, body: str) -> tuple[str, str | None, int]:
    s = get_settings(); rid = hashlib.sha256(to.lower().encode()).hexdigest()
    if not s.smtp_configured: return "skipped", "SMTP not configured", 0
    if time.time() - _last_sent.get(rid, 0) < MIN_INTERVAL_S: return "rate_limited", None, 0
    msg = EmailMessage(); msg["Subject"], msg["From"], msg["To"] = subject, s.smtp_from, to; msg.set_content(body)
    err = None
    for attempt in (1, 2, 3):
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                if s.smtp_user: smtp.login(s.smtp_user, s.smtp_password)
                if smtp.send_message(msg):
                    raise smtplib.SMTPRecipientsRefused({to: (550, b"Recipient refused")})
            _last_sent[rid] = time.time(); return "sent", None, attempt
        except Exception as e:
            err = type(e).__name__; time.sleep(0.5 * attempt)
    return "failed", err, 3

def send_plain(to: str, subject: str, body: str) -> str:
    return _smtp_send(to, subject, body)[0]

def send_email(db: Session, alert, to: str, footer: str = "") -> str:
    # Defence in depth: no delivery even if another caller invokes this directly.
    if alert.experimental:
        log.info("experimental alert %s: email blocked", alert.id)
        return "skipped_experimental"
    recipient_hash = hashlib.sha256(to.lower().encode()).hexdigest()
    if db.query(AlertDeliveryLog).filter_by(alert_id=alert.id, channel="email", recipient_hash=recipient_hash, status="sent").first():
        return "already_sent"
    body = (f"{alert.trigger_reason}\n\nSource type: {alert.source_type}\nRecommended action: {alert.recommended_action}\n\n"
            f"This is not an official warning unless the source type says 'official'. In an emergency call 112.\n{footer}")
    status, err, attempts = _smtp_send(to, f"[FLOODWATCH AI] {alert.severity.upper()} - {alert.area_name}", body)
    db.add(AlertDeliveryLog(alert_id=alert.id, channel="email", recipient_hash=hashlib.sha256(to.lower().encode()).hexdigest(),
                            status=status, error=err, attempts=attempts)); db.commit()
    log.info("email delivery %s for alert %s", status, alert.id)
    return status

def notify_subscribers(db: Session, alert, *, commit=True) -> int:
    """Fan an alert out to confirmed subscribers. NEVER for experimental (synthetic-trained) model alerts."""
    if alert.experimental:
        log.info("alert %s is experimental - subscribers not notified", alert.id); return 0
    subs = db.query(AlertSubscription).filter(AlertSubscription.confirmed.is_(True),
            or_(AlertSubscription.location_id.is_(None), AlertSubscription.location_id == alert.location_id)).all()
    base, sent = get_settings().public_base_url.rstrip("/"), 0
    for sub in subs:
        if SEV.get(alert.severity, 0) >= SEV[sub.min_severity]:
            sent += enqueue(db, alert, sub.email, subscription_id=sub.id, commit=commit)
    return sent

# SMTP can accept a message before a crash commits the result; this queue provides
# at-least-once attempts, not an exactly-once or inbox-delivery guarantee.
def enqueue(db, alert, to: str, subscription_id=None, *, commit=True):
    from ..models.entities import NotificationJob
    from sqlalchemy.exc import IntegrityError
    if alert.experimental or alert.status == 'expired': return False
    key = hashlib.sha256(to.lower().encode()).hexdigest()
    try:
        with db.begin_nested():
            db.add(NotificationJob(alert_id=alert.id, recipient_hash=key, recipient=to if subscription_id is None else None, subscription_id=subscription_id))
            db.flush()
        if commit: db.commit()
        return True
    except IntegrityError:
        return False


def process_queue(db, limit=50):
    from datetime import datetime, timezone, timedelta
    from pathlib import Path
    from filelock import FileLock, Timeout
    from ..models.entities import NotificationJob, Alert, AdvisoryValidity, AlertEvidence
    counts = {'sent':0, 'deferred':0, 'cancelled':0, 'failed':0}
    s=get_settings()
    if not s.smtp_configured: return counts
    lock=FileLock(str(Path(s.upload_dir).resolve()/'.mail-queue.lock'),timeout=0)
    try:
        with lock:
            now=datetime.now(timezone.utc)
            jobs=db.query(NotificationJob).filter(NotificationJob.status=='pending', NotificationJob.next_attempt_at<=now).order_by(NotificationJob.next_attempt_at, NotificationJob.id).limit(limit).all()
            for j in jobs:
                a=db.get(Alert,j.alert_id); sub=db.get(AlertSubscription,j.subscription_id) if j.subscription_id else None
                validity=db.query(AdvisoryValidity).filter_by(alert_id=j.alert_id).first()
                expired=validity and validity.valid_until.replace(tzinfo=validity.valid_until.tzinfo or timezone.utc)<=now
                evidence=db.get(AlertEvidence,j.alert_id)
                stale_weather = a and a.source_type=='weather_threshold' and (not evidence or now-evidence.observation_at.replace(tzinfo=evidence.observation_at.tzinfo or timezone.utc)>timedelta(hours=3))
                if not a or a.experimental or a.status=='expired' or expired or stale_weather or (a.source_type=='official' and not validity) or (j.subscription_id and (not sub or not sub.confirmed or SEV.get(a.severity,0)<SEV.get(sub.min_severity,99))):
                    j.status='cancelled'; counts['cancelled']+=1; db.commit(); continue
                to=sub.email if sub else j.recipient
                if not to or hashlib.sha256(to.lower().encode()).hexdigest()!=j.recipient_hash:
                    j.status='cancelled'; counts['cancelled']+=1; db.commit(); continue
                footer=f"Unsubscribe: {s.public_base_url.rstrip('/')}/api/v1/subscriptions/unsubscribe?token={sub.token}" if sub else ''
                recent=db.query(AlertDeliveryLog).filter_by(recipient_hash=j.recipient_hash,status='sent').filter(AlertDeliveryLog.created_at>now-timedelta(seconds=MIN_INTERVAL_S)).first()
                status='rate_limited' if recent and recent.alert_id!=a.id else send_email(db,a,to,footer)
                if status in ('sent','already_sent'):
                    j.status='sent'; counts['sent']+=1
                else:
                    j.last_error=status
                    if status not in ('rate_limited','skipped'): j.attempts+=1
                    if j.attempts>=5:
                        j.status='failed'; counts['failed']+=1
                    else:
                        j.next_attempt_at=now+timedelta(seconds=min(3600, max(60, 60*2**j.attempts))); counts['deferred']+=1
                db.commit()
    except Timeout:
        pass
    return counts
