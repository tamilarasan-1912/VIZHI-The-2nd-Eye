from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentDevice, DbSession, rate_limit_device
from app.core.security import utcnow
from app.models import UsageSession
from app.schemas.sessions import SessionCreate, SessionEnd, SessionOut

router = APIRouter(prefix="/sessions", tags=["sessions"], dependencies=[Depends(rate_limit_device)])


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
async def start_session(body: SessionCreate, db: DbSession, device: CurrentDevice) -> UsageSession:
    row = UsageSession(device_id=device.id, mode=body.mode, network_mode=body.network_mode)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


@router.patch("/{session_id}", response_model=SessionOut)
async def end_session(
    session_id: uuid.UUID, _: SessionEnd, db: DbSession, device: CurrentDevice
) -> UsageSession:
    row = await db.get(UsageSession, session_id)
    if row is None or row.device_id != device.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    if row.ended_at is None:
        row.ended_at = utcnow()
        await db.commit()
        await db.refresh(row)
    return row
