from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, select

from app.api.deps import AppSettings, CurrentDevice, DbSession, rate_limit_device
from app.models import AlertHistory, UsageSession, UserPreferences
from app.schemas.alerts import AlertBatch, AlertBatchResult, AlertOut

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(rate_limit_device)])


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    db: DbSession,
    device: CurrentDevice,
    priority: Annotated[
        list[int] | None, Query(description="Filter, e.g. ?priority=0&priority=1")
    ] = None,
    since: datetime | None = None,
    before: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[AlertHistory]:
    if priority and any(p < 0 or p > 4 for p in priority):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "priority must be 0..4")
    query = select(AlertHistory).where(AlertHistory.device_id == device.id)
    if priority:
        query = query.where(AlertHistory.priority.in_(priority))
    if since is not None:
        query = query.where(AlertHistory.created_at >= since)
    if before is not None:
        query = query.where(AlertHistory.created_at < before)
    rows = await db.scalars(query.order_by(AlertHistory.created_at.desc()).limit(limit))
    return list(rows)


@router.post(":batch", response_model=AlertBatchResult, status_code=status.HTTP_201_CREATED)
async def upload_alerts(
    body: AlertBatch, db: DbSession, device: CurrentDevice, settings: AppSettings
) -> AlertBatchResult:
    prefs = await db.get(UserPreferences, device.id)
    if prefs is None or not prefs.history_sync_enabled:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Alert history sync is disabled in preferences"
        )
    if len(body.alerts) > settings.max_alert_batch:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"At most {settings.max_alert_batch} alerts per batch",
        )
    session_ids = {a.session_id for a in body.alerts if a.session_id is not None}
    if session_ids:
        owned = set(
            await db.scalars(
                select(UsageSession.id).where(
                    UsageSession.id.in_(session_ids), UsageSession.device_id == device.id
                )
            )
        )
        if owned != session_ids:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id in batch")
    db.add_all(AlertHistory(device_id=device.id, **alert.model_dump()) for alert in body.alerts)
    await db.commit()
    return AlertBatchResult(stored=len(body.alerts))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_all_alerts(db: DbSession, device: CurrentDevice) -> Response:
    await db.execute(delete(AlertHistory).where(AlertHistory.device_id == device.id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
