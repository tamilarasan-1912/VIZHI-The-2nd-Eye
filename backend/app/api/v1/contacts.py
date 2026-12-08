from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select, update

from app.api.deps import AppSettings, CurrentDevice, DbSession, rate_limit_device
from app.models import EmergencyContact
from app.schemas.contacts import ContactCreate, ContactOut, ContactUpdate
from app.services.auth import lock_device

router = APIRouter(
    prefix="/emergency-contacts",
    tags=["emergency-contacts"],
    dependencies=[Depends(rate_limit_device)],
)


async def _clear_primary(db: DbSession, device_id: uuid.UUID) -> None:
    await db.execute(
        update(EmergencyContact)
        .where(EmergencyContact.device_id == device_id, EmergencyContact.is_primary.is_(True))
        .values(is_primary=False)
    )


async def _get_owned(
    db: DbSession, device_id: uuid.UUID, contact_id: uuid.UUID
) -> EmergencyContact:
    contact = await db.get(EmergencyContact, contact_id)
    if contact is None or contact.device_id != device_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    return contact


@router.get("", response_model=list[ContactOut])
async def list_contacts(db: DbSession, device: CurrentDevice) -> list[EmergencyContact]:
    rows = await db.scalars(
        select(EmergencyContact)
        .where(EmergencyContact.device_id == device.id)
        .order_by(EmergencyContact.is_primary.desc(), EmergencyContact.created_at)
    )
    return list(rows)


@router.post("", response_model=ContactOut, status_code=status.HTTP_201_CREATED)
async def create_contact(
    body: ContactCreate, db: DbSession, device: CurrentDevice, settings: AppSettings
) -> EmergencyContact:
    await lock_device(db, device.id)
    count = await db.scalar(
        select(func.count())
        .select_from(EmergencyContact)
        .where(EmergencyContact.device_id == device.id)
    )
    if (count or 0) >= settings.max_emergency_contacts:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"At most {settings.max_emergency_contacts} emergency contacts are allowed",
        )
    make_primary = body.is_primary or count == 0
    if make_primary:
        await _clear_primary(db, device.id)
    contact = EmergencyContact(
        device_id=device.id,
        name=body.name,
        phone_e164=body.phone_e164,
        relationship=body.relationship,
        is_primary=make_primary,
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact


@router.put("/{contact_id}", response_model=ContactOut)
async def update_contact(
    contact_id: uuid.UUID, body: ContactUpdate, db: DbSession, device: CurrentDevice
) -> EmergencyContact:
    changes = body.model_dump(exclude_unset=True)
    if changes.get("is_primary") is True:
        await lock_device(db, device.id)
    contact = await _get_owned(db, device.id, contact_id)
    if changes.get("is_primary") is True and not contact.is_primary:
        await _clear_primary(db, device.id)
    for field in ("name", "phone_e164", "is_primary"):
        if changes.get(field) is not None:
            setattr(contact, field, changes[field])
    if "relationship" in changes:
        contact.relationship = changes["relationship"]
    await db.commit()
    await db.refresh(contact)
    return contact


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(contact_id: uuid.UUID, db: DbSession, device: CurrentDevice) -> Response:
    contact = await _get_owned(db, device.id, contact_id)
    await db.delete(contact)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
