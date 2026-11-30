"""Integration tests - require fastapi/sqlalchemy/httpx (pip install -r requirements.txt). Skipped otherwise."""
import os, secrets, pytest, tempfile
from pathlib import Path
_test_dir = tempfile.TemporaryDirectory(prefix="floodwatch-tests-")
_test_root = Path(_test_dir.name)
pytest.importorskip("fastapi"); pytest.importorskip("sqlalchemy"); pytest.importorskip("httpx")
os.environ.update(DATABASE_URL=f"sqlite:///{_test_root / 'test.db'}", SCHEDULER_ENABLED="false", DEMO_MODE="true", UPLOAD_DIR=str(_test_root / "uploads"),
                  SECRET_KEY=secrets.token_urlsafe(32), ADMIN_EMAIL="admin@example.com", ADMIN_PASSWORD=secrets.token_urlsafe(18))
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c: yield c

def test_health(client):
    r = client.get("/api/v1/health"); assert r.status_code == 200 and r.json()["database"] is True

def test_flood_zones_are_labelled_sample(client):
    j = client.get("/api/v1/flood-zones").json()
    assert j["total"] >= 12 and all(f["properties"]["is_sample"] for f in j["features"])

def test_prediction_validates_coordinates(client):
    assert client.post("/api/v1/predictions", json={"lat": 123, "lon": 0}).status_code == 422

def test_protected_endpoints_require_auth(client):
    assert client.post("/api/v1/alerts/rules", json={}).status_code == 401
    assert client.patch("/api/v1/incidents/1", json={"status": "validated"}).status_code == 401

def test_incident_flow_and_privacy(client):
    assert client.post("/api/v1/auth/register", json={"email": "c@example.com", "display_name": "Cit", "password": "longpassword1"}).status_code in (200, 201)
    tok = client.post("/api/v1/auth/login", json={"email": "c@example.com", "password": "longpassword1"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    data = dict(lat=12.93, lon=77.68, occurred_at="2024-07-01T10:00:00Z", severity="High", description="Water on the road near the junction")
    r = client.post("/api/v1/incidents", data=data, headers=h); assert r.status_code == 201 and "reporter_id" not in r.json()
    assert client.post("/api/v1/incidents", data={**data, "lat": 999}, headers=h).status_code == 422
    bad = client.post("/api/v1/incidents", data=data, files={"image": ("x.png", b"not an image", "image/png")}, headers=h)
    assert bad.status_code == 415
    assert client.patch(f"/api/v1/incidents/{r.json()['id']}", json={"status": "validated"}, headers=h).status_code == 403
    ids = [i["id"] for i in client.get("/api/v1/incidents").json()["items"]]
    assert r.json()["id"] not in ids      # pending stays hidden from the public

def test_alert_duplicate_suppression(client):
    from app.db.session import SessionLocal
    from app.services import alert_service
    with SessionLocal() as db:
        pred = {"risk_score": 80.0, "experimental": True}
        a1 = alert_service.evaluate(db, "Bellandur", 1, pred, {}); a2 = alert_service.evaluate(db, "Bellandur", 1, pred, {})
        assert len(a1) >= 1 and len(a2) == 0

def test_experimental_alert_never_emails(client, monkeypatch):
    from app.db.session import SessionLocal
    from app.models.entities import AlertRule
    from app.services import alert_service, notification_service
    def forbidden(*args, **kwargs):
        pytest.fail('experimental alert attempted email delivery')
    monkeypatch.setattr(notification_service, 'send_email', forbidden)
    with SessionLocal() as db:
        for rule in db.query(AlertRule).filter_by(source_type='model_prediction').all():
            rule.notify_email='test@example.com'
        db.commit()
        alerts=alert_service.evaluate(db,'Hebbal',8,{'risk_score':100,'experimental':True},{})
        assert alerts and all(a.experimental for a in alerts)

def test_subscription_without_smtp_requires_confirmation(client):
    from app.db.session import SessionLocal
    from app.models.entities import AlertSubscription
    r=client.post('/api/v1/subscriptions',json={'email':'subscriber@example.com','min_severity':'High'})
    assert r.status_code==202
    with SessionLocal() as db:
        sub=db.query(AlertSubscription).filter_by(email='subscriber@example.com').one()
        assert not sub.confirmed
        token=sub.token
    assert client.get('/api/v1/subscriptions/confirm',params={'token':token}).status_code==200
    with SessionLocal() as db:
        assert not db.query(AlertSubscription).filter_by(email='subscriber@example.com').one().confirmed
    assert client.post('/api/v1/subscriptions/confirm',data={'token':token}).status_code==200
    with SessionLocal() as db:
        assert db.query(AlertSubscription).filter_by(email='subscriber@example.com').one().confirmed
    assert client.get('/api/v1/subscriptions/unsubscribe',params={'token':token}).status_code==200
    with SessionLocal() as db:
        assert db.query(AlertSubscription).filter_by(email='subscriber@example.com').count()==1
    assert client.post('/api/v1/subscriptions/unsubscribe',data={'token':token}).status_code==200
    with SessionLocal() as db:
        assert db.query(AlertSubscription).filter_by(email='subscriber@example.com').count()==0

def _mock_weather(monkeypatch, *, hours_ago=0, stale=False, gap=False):
    import pandas as pd
    from app.services import weather_service
    end = pd.Timestamp.now(tz='UTC').floor('h') - pd.Timedelta(hours=hours_ago)
    times = pd.date_range(end=end, periods=36, freq='h')
    if gap: times = times.delete(-4)
    frame = pd.DataFrame({'time': times, 'precip_mm': 0.1, 'humidity': 85., 'temp_c': 24.})
    monkeypatch.setattr(weather_service, 'hourly_frame', lambda *args: (frame.copy(), {'_stale': stale, '_cached': True}))

def test_prediction_success_and_provenance(client, monkeypatch):
    _mock_weather(monkeypatch)
    r = client.post('/api/v1/predictions', json={'lat':12.9304, 'lon':77.6784})
    assert r.status_code == 201, r.text
    v = r.json()
    assert v['experimental'] and 0 <= v['probability'] <= 1
    assert v['horizon_hours'] == 3 and v['location']['name'] == 'Bellandur'
    assert v['provenance']['weather_cached'] is True
    assert v['provenance']['static_source'] == 'illustrative sample'
    saved = client.get(f"/api/v1/predictions/{v['id']}").json()
    assert saved['provenance'] == v['provenance']

@pytest.mark.parametrize('hours_ago,stale,gap,reason', [(4,False,False,'stale_weather'),(0,True,False,'stale_weather'),(0,False,True,'insufficient_data')])
def test_prediction_refusal_on_weather(client, monkeypatch, hours_ago, stale, gap, reason):
    _mock_weather(monkeypatch, hours_ago=hours_ago, stale=stale, gap=gap)
    r = client.post('/api/v1/predictions', json={'lat':12.9304, 'lon':77.6784})
    assert r.status_code == 503 and r.json()['detail']['code'] == reason
    assert 'probability' not in r.json()['detail']

def test_prediction_refusal_on_no_zone(client):
    r = client.post('/api/v1/predictions', json={'lat':0, 'lon':0})
    assert r.status_code == 503 and r.json()['detail']['code'] == 'no_static_data'

def test_prediction_refusal_on_missing_model(client, monkeypatch):
    from app.ml import predict as pred, model_registry
    _mock_weather(monkeypatch)
    def unavailable(): raise model_registry.ModelUnavailable('test: model absent')
    monkeypatch.setattr(pred, 'load_latest', unavailable)
    r = client.post('/api/v1/predictions', json={'lat':12.9304, 'lon':77.6784})
    assert r.status_code == 503 and r.json()['detail']['code'] == 'model_unavailable'

def test_prediction_refusal_on_provider_failure(client, monkeypatch):
    from app.services import weather_service
    def unavailable(*args): raise weather_service.WeatherUnavailable('test: no network')
    monkeypatch.setattr(weather_service, 'hourly_frame', unavailable)
    r = client.post('/api/v1/predictions', json={'lat':12.9304, 'lon':77.6784})
    assert r.status_code == 503 and r.json()['detail']['code'] == 'weather_unavailable'

def test_admin_moderates_incident(client):
    auth = client.post('/api/v1/auth/login', json={'email':'admin@example.com', 'password':os.environ['ADMIN_PASSWORD']})
    assert auth.status_code == 200
    h = {'Authorization':'Bearer '+auth.json()['access_token']}
    pending = client.get('/api/v1/incidents?status=pending', headers=h).json()['items']
    assert pending
    item = pending[0]
    assert client.patch(f"/api/v1/incidents/{item['id']}", json={'status':'validated'}, headers=h).status_code == 200
    public = next(i for i in client.get('/api/v1/incidents').json()['items'] if i['id']==item['id'])
    assert 'reporter_id' not in public

def test_rule_source_cannot_be_mislabeled(client):
    auth = client.post('/api/v1/auth/login', json={'email':'admin@example.com', 'password':os.environ['ADMIN_PASSWORD']})
    h = {'Authorization':'Bearer '+auth.json()['access_token']}
    r = client.post('/api/v1/alerts/rules', json={'name':'Invalid rule','metric':'risk_score','threshold':30,'severity':'High','source_type':'weather_threshold'}, headers=h)
    assert r.status_code == 422

def test_mock_smtp_delivery_and_log(client, monkeypatch):
    from app.core.config import get_settings
    from app.models.entities import Alert, AlertDeliveryLog
    from app.db.session import SessionLocal
    from app.services import notification_service as ns
    delivered=[]
    class FakeSMTP:
        def __init__(self,*a,**k): pass
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def starttls(self, **kwargs): pass
        def login(self,*a): pass
        def send_message(self,m): delivered.append(m)
    monkeypatch.setattr(ns.smtplib, 'SMTP', FakeSMTP)
    monkeypatch.setattr(get_settings(), 'smtp_host','fixture.invalid')
    monkeypatch.setattr(get_settings(), 'smtp_from','sender@example.com')
    with SessionLocal() as db:
        alert=Alert(area_name='Test fixture only',severity='High',source_type='weather_threshold',trigger_reason='Offline test only',recommended_action='No action',dedup_key='fixture:mail',experimental=False)
        db.add(alert);db.commit()
        assert ns.send_email(db,alert,'delivery@example.com')=='sent'
        assert len(delivered)==1
        assert ns.send_email(db,alert,'delivery@example.com')=='already_sent'
        assert len(delivered)==1
        assert db.query(AlertDeliveryLog).filter_by(alert_id=alert.id,status='sent').count()==1
        alert.experimental=True
        assert ns.send_email(db,alert,'other@example.com')=='skipped_experimental'
        assert len(delivered)==1

def test_weather_alerts_without_model(client, monkeypatch):
    import pandas as pd
    from app.tasks import scheduler
    from app.services import weather_service, prediction_service
    from app.models.entities import Alert
    from app.db.session import SessionLocal
    times = pd.date_range(end=pd.Timestamp.now(tz='UTC').floor('h'), periods=30, freq='h')
    frame = pd.DataFrame({'time':times,'precip_mm':15.0})
    monkeypatch.setattr(weather_service,'hourly_frame',lambda *args: (frame.copy(), {}))
    def no_model(*args):
        raise prediction_service.PredictionUnavailable('Missing model','model_unavailable')
    monkeypatch.setattr(prediction_service,'run_prediction',no_model)
    first=scheduler.refresh_once()
    assert first['weather_ok']==12 and first['failed']==12 and first['new_alerts']==24
    assert scheduler.refresh_once()['new_alerts']==0
    with SessionLocal() as db:
        rows=db.query(Alert).filter_by(source_type='weather_threshold',status='active').filter(Alert.rule_id.isnot(None)).all()
        assert len(rows)==24 and all('not an official flood warning' in a.trigger_reason for a in rows)
    monkeypatch.setattr(weather_service,'hourly_frame',lambda *args: (frame.copy(), {'_stale':True}))
    assert scheduler.refresh_once()['weather_failed']==12
    with SessionLocal() as db:
        assert db.query(Alert).filter_by(source_type='weather_threshold',status='active').filter(Alert.rule_id.isnot(None)).count()==24
    frame['precip_mm']=0.0
    monkeypatch.setattr(weather_service,'hourly_frame',lambda *args: (frame.copy(), {}))
    assert scheduler.refresh_once()['new_alerts']==0
    with SessionLocal() as db:
        assert db.query(Alert).filter_by(source_type='weather_threshold',status='active').filter(Alert.rule_id.isnot(None)).count()==0

def test_weather_alert_missing_window(client, monkeypatch):
    import pandas as pd
    from app.services import weather_service, weather_alerts
    times=pd.date_range(end=pd.Timestamp.now(tz='UTC').floor('h'),periods=30,freq='h').delete(-2)
    monkeypatch.setattr(weather_service,'hourly_frame',lambda *args:(pd.DataFrame({'time':times,'precip_mm':20.}),{}))
    vals,_=weather_alerts.rainfall_inputs(12.93,77.68)
    assert vals=={'rain_1h':20.,'rain_3h':None,'rain_24h':None}


def _admin_headers(client):
    r=client.post('/api/v1/auth/login',json={'email':'admin@example.com','password':os.environ['ADMIN_PASSWORD']})
    assert r.status_code==200, r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}


def test_private_image_and_reencoding(client):
    import io
    from PIL import Image
    from app.db.session import SessionLocal
    from app.models.entities import Incident
    h=_admin_headers(client)
    buf=io.BytesIO(); Image.new('RGB',(10,10),'blue').save(buf,format='PNG')
    data=dict(lat=12.93,lon=77.68,occurred_at='2024-07-01T10:00:00Z',severity='High',description='Test private incident image')
    r=client.post('/api/v1/incidents',data=data,files={'image':('test.png',buf.getvalue(),'image/png')},headers=h)
    assert r.status_code==201,r.text
    i=r.json()['id']; path=f'/api/v1/incidents/{i}/image'
    with SessionLocal() as db: name=db.get(Incident,i).image_path
    assert client.get('/uploads/'+name).status_code==404
    assert client.get(path).status_code==404
    assert client.get(path,headers=h).status_code==200
    assert client.patch(f'/api/v1/incidents/{i}',json={'status':'validated'},headers=h).status_code==200
    assert client.get(path).headers['content-type']=='image/jpeg'
    bad=client.post('/api/v1/incidents',data=data,files={'image':('fake.png',b'\x89PNG\r\n\x1a\ninvalid','image/png')},headers=h)
    assert bad.status_code==415


def test_incident_export_no_invented_duration(client):
    import csv, io
    h=_admin_headers(client)
    r=client.get('/api/v1/incidents/export-events.csv',headers=h)
    assert r.status_code==200
    rows=list(csv.DictReader(io.StringIO(r.text)))
    assert rows and all(row['verified']=='false' and not row['start_hour'] and not row['end_hour'] for row in rows)


def test_advisory_expiry_and_acknowledge(client,monkeypatch):
    from datetime import datetime, timezone, timedelta
    from app.db.session import SessionLocal
    from app.models.entities import AdvisoryValidity
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(),'official_source_hosts','example.com')
    h=_admin_headers(client)
    now=datetime.now(timezone.utc)
    body=dict(area_name='Bellandur',severity='High',message='Controlled test advisory only',source_url='https://example.com/advisory',external_id='fixture',issuer='Fixture authority',source_issued_at=(now-timedelta(minutes=10)).isoformat(),valid_from=(now-timedelta(minutes=5)).isoformat(),valid_until=(now+timedelta(hours=1)).isoformat(),source_reviewed=True)
    assert client.post('/api/v1/alerts/official',json={**body,'source_url':'https://example.com.evil.invalid/advisory'},headers=h).status_code==422
    r=client.post('/api/v1/alerts/official',json=body,headers=h); assert r.status_code==201,r.text
    aid=r.json()['id']
    assert client.post('/api/v1/alerts/official',json=body,headers=h).status_code==409
    with SessionLocal() as db:
        db.query(AdvisoryValidity).filter_by(alert_id=aid).one().valid_until=datetime.now(timezone.utc)-timedelta(minutes=1);db.commit()
    assert client.patch(f'/api/v1/alerts/{aid}/acknowledge',json={},headers=h).status_code==409


def test_notification_queue_retry_survives_session(client,monkeypatch):
    from datetime import datetime,timezone,timedelta
    from app.db.session import SessionLocal
    from app.models.entities import Alert, NotificationJob, AlertEvidence
    from app.services import notification_service as ns
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(),'smtp_host','test.invalid');monkeypatch.setattr(get_settings(),'smtp_from','sender@example.com')
    with SessionLocal() as db:
        a=Alert(area_name='Queue fixture',severity='High',source_type='weather_threshold',trigger_reason='Test',recommended_action='Test',dedup_key='queue:fixture',experimental=False)
        db.add(a);db.flush(); aid=a.id
        db.add(AlertEvidence(alert_id=aid,observation_at=datetime.now(timezone.utc)));db.commit()
        assert ns.enqueue(db,a,'queue@example.com')
        assert not ns.enqueue(db,a,'queue@example.com')
    monkeypatch.setattr(ns,'send_email',lambda *a,**k:'failed')
    with SessionLocal() as db:
        ns.process_queue(db)
        j=db.query(NotificationJob).filter_by(alert_id=aid).one();assert j.attempts==1 and j.status=='pending'
        j.next_attempt_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.commit()
    monkeypatch.setattr(ns,'send_email',lambda *a,**k:'sent')
    with SessionLocal() as db:
        ns.process_queue(db)
        assert db.query(NotificationJob).filter_by(alert_id=aid).one().status=='sent'


def test_subscription_resend_rotates_pending_token(client):
    from app.db.session import SessionLocal
    from app.models.entities import AlertSubscription
    body={'email':'resend@example.com','min_severity':'High'}
    assert client.post('/api/v1/subscriptions',json=body).status_code==202
    with SessionLocal() as db: token=db.query(AlertSubscription).filter_by(email=body['email']).one().token
    assert client.post('/api/v1/subscriptions',json=body).status_code==202
    with SessionLocal() as db: assert db.query(AlertSubscription).filter_by(email=body['email']).one().token!=token


def test_logout_revokes_token(client):
    auth=client.post('/api/v1/auth/login',json={'email':'c@example.com','password':'longpassword1'})
    assert auth.status_code==200,auth.text
    h={'Authorization':'Bearer '+auth.json()['access_token']}
    assert client.get('/api/v1/auth/me',headers=h).status_code==200
    assert client.post('/api/v1/auth/logout',headers=h).status_code==200
    assert client.get('/api/v1/auth/me',headers=h).status_code==401


def test_monitoring_cycle_lock(client,monkeypatch):
    from filelock import FileLock
    from app.tasks import scheduler
    from app.core.config import get_settings
    lock=FileLock(str(Path(get_settings().upload_dir).resolve()/'.monitoring.lock'))
    monkeypatch.setattr(scheduler,'_refresh_once',lambda:pytest.fail('Overlapping refresh executed'))
    with lock: assert scheduler.refresh_once()['status']=='busy'


def test_model_report_matches_active_artifact(client):
    model=client.get('/api/v1/health').json()['model']; report=client.get('/api/v1/analytics/model-performance').json()
    assert model['available'] and report['version']==model['version'] and report['experimental'] is True
