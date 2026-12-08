from fastapi import APIRouter

from app.api.v1 import alerts, auth, contacts, health, me, preferences, sessions

api_router = APIRouter(prefix="/api/v1")
for module in (health, auth, preferences, contacts, sessions, alerts, me):
    api_router.include_router(module.router)
