from __future__ import annotations

import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_token,
    utcnow,
)
from tests.conftest import make_settings


def test_access_token_round_trip() -> None:
    settings = make_settings()
    device_id = uuid.uuid4()
    claims = decode_access_token(settings, create_access_token(settings, device_id, 3))
    assert claims.device_id == device_id
    assert claims.token_version == 3


def test_rejects_token_signed_with_other_secret() -> None:
    token = create_access_token(make_settings(jwt_secret="a" * 40), uuid.uuid4(), 0)
    with pytest.raises(InvalidTokenError):
        decode_access_token(make_settings(jwt_secret="b" * 40), token)


def test_rejects_expired_token() -> None:
    settings = make_settings()
    past = utcnow() - timedelta(hours=1)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "tv": 0,
            "typ": "access",
            "iss": settings.jwt_issuer,
            "iat": int(past.timestamp()),
            "exp": int((past + timedelta(minutes=1)).timestamp()),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, token)


@pytest.mark.parametrize(
    ("override", "reason"),
    [({"typ": "refresh"}, "type"), ({"iss": "someone-else"}, "issuer"), ({"sub": "nope"}, "sub")],
)
def test_rejects_bad_claims(override: dict[str, str], reason: str) -> None:
    settings = make_settings()
    now = utcnow()
    claims: dict[str, object] = {
        "sub": str(uuid.uuid4()),
        "tv": 0,
        "typ": "access",
        "iss": settings.jwt_issuer,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
    }
    claims.update(override)
    token = jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, token)


def test_rejects_alg_none() -> None:
    settings = make_settings()
    token = jwt.encode({"sub": str(uuid.uuid4())}, key="", algorithm="none")
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, token)


def test_refresh_tokens_are_random_and_hash_is_stable() -> None:
    a, b = generate_refresh_token(), generate_refresh_token()
    assert a != b
    assert len(a) >= 64
    assert hash_token(a) == hash_token(a)
    assert len(hash_token(a)) == 64


def test_settings_reject_short_jwt_secret() -> None:
    with pytest.raises(ValueError, match="at least 32"):
        make_settings(jwt_secret="short")
