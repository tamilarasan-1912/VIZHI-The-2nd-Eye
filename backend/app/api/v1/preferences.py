from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import delete

from app.api.deps import CurrentDevice, DbSession, rate_limit_device
from app.models import AlertHistory, UserPreferences
from app.schemas.preferences import PreferencesOut, PreferencesUpdate

router = APIRouter(
    prefix="/preferences", tags=["preferences"], dependencies=[Depends(rate_limit_device)]
)


async def _load(db: DbSession, device: CurrentDevice) -> UserPreferences:
    prefs = await db.get(UserPreferences, device.id)
    if prefs is None:
        prefs = UserPreferences(device_id=device.id)
        db.add(prefs)
        await db.commit()
        await db.refresh(prefs)
    return prefs


@router.get("", response_model=PreferencesOut)
async def get_preferences(db: DbSession, device: CurrentDevice) -> UserPreferences:
    return await _load(db, device)


@router.put("", response_model=PreferencesOut)
async def update_preferences(
    body: PreferencesUpdate, db: DbSession, device: CurrentDevice
) -> UserPreferences:
    prefs = await _load(db, device)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(prefs, field, value)
    if body.history_sync_enabled is False:
        # Opting out of sync removes the server copy of alert history (ARCHITECTURE §10).
        await db.execute(delete(AlertHistory).where(AlertHistory.device_id == device.id))
    await db.commit()
    await db.refresh(prefs)
    return prefs
