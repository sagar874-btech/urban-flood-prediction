from fastapi import APIRouter
from . import alerts_incidents, analytics_models, auth, predictions, subscriptions, weather_geo, research

api_router = APIRouter(prefix="/api/v1")
for m in (auth, weather_geo, predictions, alerts_incidents, subscriptions, analytics_models, research):
    api_router.include_router(m.router)
