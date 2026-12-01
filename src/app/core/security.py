import asyncio
import time
from typing import Any

import httpx
from jose import JWTError, jwt

from app.core.config import Settings

JWT_ALGORITHM = "RS256"
JWKS_CACHE_TTL_SECONDS = 300.0
JWKS_REQUEST_TIMEOUT_SECONDS = 5.0

JWK = dict[str, Any]
JWKS = tuple[JWK, ...]


class InvalidAccessTokenError(Exception):
    pass


class KeycloakUnavailableError(Exception):
    pass


_jwks_cache: dict[str, tuple[float, JWKS]] = {}
_jwks_cache_lock = asyncio.Lock()


async def _fetch_jwks(jwks_url: str) -> JWKS:
    try:
        async with httpx.AsyncClient(timeout=JWKS_REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(jwks_url)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        raise KeycloakUnavailableError from exc
    except ValueError as exc:
        raise KeycloakUnavailableError from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("keys"), list):
        raise KeycloakUnavailableError

    keys = tuple(
        key
        for key in payload["keys"]
        if isinstance(key, dict) and isinstance(key.get("kid"), str) and key["kid"]
    )
    if not keys:
        raise KeycloakUnavailableError
    return keys


async def _get_jwks(
    jwks_url: str,
    *,
    force_refresh: bool = False,
) -> tuple[JWKS, bool]:
    cached = _jwks_cache.get(jwks_url)
    if (
        not force_refresh
        and cached is not None
        and time.monotonic() - cached[0] < JWKS_CACHE_TTL_SECONDS
    ):
        return cached[1], True

    async with _jwks_cache_lock:
        cached = _jwks_cache.get(jwks_url)
        if (
            not force_refresh
            and cached is not None
            and time.monotonic() - cached[0] < JWKS_CACHE_TTL_SECONDS
        ):
            return cached[1], True

        keys = await _fetch_jwks(jwks_url)
        _jwks_cache[jwks_url] = (time.monotonic(), keys)
        return keys, False


def _find_signing_key(jwks: JWKS, kid: str) -> JWK | None:
    for key in jwks:
        if (
            key.get("kid") == kid
            and key.get("kty") == "RSA"
            and key.get("use", "sig") == "sig"
            and key.get("alg", JWT_ALGORITHM) == JWT_ALGORITHM
        ):
            return key
    return None


async def verify_access_token(token: str, settings: Settings) -> dict[str, Any]:
    if settings.jwks_url is None or settings.issuer is None:
        raise KeycloakUnavailableError

    try:
        header: dict[str, Any] = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise InvalidAccessTokenError from exc

    if not isinstance(header, dict):
        raise InvalidAccessTokenError
    kid = header.get("kid")
    if not isinstance(kid, str) or not kid or header.get("alg") != JWT_ALGORITHM:
        raise InvalidAccessTokenError

    jwks_url = str(settings.jwks_url)
    jwks, was_cached = await _get_jwks(jwks_url)
    signing_key = _find_signing_key(jwks, kid)
    if signing_key is None and was_cached:
        jwks, _ = await _get_jwks(jwks_url, force_refresh=True)
        signing_key = _find_signing_key(jwks, kid)
    if signing_key is None:
        raise InvalidAccessTokenError

    try:
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=[JWT_ALGORITHM],
            audience=settings.keycloak_audience,
            issuer=str(settings.issuer),
            options={
                "require_aud": True,
                "require_exp": True,
                "require_iss": True,
                "verify_aud": True,
                "verify_exp": True,
                "verify_iss": True,
                "verify_signature": True,
            },
        )
    except JWTError as exc:
        raise InvalidAccessTokenError from exc

    if not isinstance(claims, dict):
        raise InvalidAccessTokenError
    return claims
