from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import AppSettings, CurrentDevice, DbSession, rate_limit_ip
from app.schemas.auth import DeviceRegisterRequest, RefreshRequest, TokenResponse
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_response(issued: auth_service.IssuedTokens) -> TokenResponse:
    return TokenResponse(
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        expires_in=issued.expires_in,
        device_id=issued.device_id,
    )


@router.post(
    "/device",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_ip("auth_device"))],
)
async def register_device(
    body: DeviceRegisterRequest, db: DbSession, settings: AppSettings
) -> TokenResponse:
    try:
        issued = await auth_service.register_device(
            db,
            settings,
            install_id=body.install_id,
            platform=body.platform,
            app_version=body.app_version,
        )
    except auth_service.DeviceRevokedError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from None
    return _to_response(issued)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_ip("auth_refresh"))],
)
async def refresh(body: RefreshRequest, db: DbSession, settings: AppSettings) -> TokenResponse:
    try:
        issued = await auth_service.rotate_refresh_token(db, settings, body.refresh_token)
    except auth_service.AuthError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, str(exc), headers={"WWW-Authenticate": "Bearer"}
        ) from None
    return _to_response(issued)


@router.post("/revoke", status_code=status.HTTP_204_NO_CONTENT)
async def revoke(device: CurrentDevice, db: DbSession) -> Response:
    await auth_service.revoke_all(db, device)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
