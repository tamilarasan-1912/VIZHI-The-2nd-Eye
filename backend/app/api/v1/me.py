from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import delete

from app.api.deps import CurrentDevice, DbSession, rate_limit_device
from app.models import Device

router = APIRouter(prefix="/me", tags=["me"], dependencies=[Depends(rate_limit_device)])


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(db: DbSession, device: CurrentDevice) -> Response:
    """Erase the device and, via ON DELETE CASCADE, every row linked to it."""
    await db.execute(delete(Device).where(Device.id == device.id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
