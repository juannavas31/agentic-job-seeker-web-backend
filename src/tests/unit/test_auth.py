import base64
import time
from typing import Annotated, Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from jose import jwt

from app.api import deps
from app.core import security
from app.core.config import Settings
from app.schemas.auth import UserClaims


@pytest.fixture(scope="module")
def signing_material() -> tuple[bytes, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_numbers = private_key.public_key().public_numbers()

    def encode_integer(value: int) -> str:
        byte_length = (value.bit_length() + 7) // 8
        encoded = value.to_bytes(byte_length, "big")
        return base64.urlsafe_b64encode(encoded).rstrip(b"=").decode("ascii")

    jwk = {
        "kty": "RSA",
        "kid": "test-key",
        "use": "sig",
        "alg": "RS256",
        "n": encode_integer(public_numbers.n),
        "e": encode_integer(public_numbers.e),
    }
    return private_pem, jwk


@pytest.fixture
def settings() -> Settings:
    return Settings(
        keycloak_url="https://keycloak.example.test",
        realm="job-seeker",
        keycloak_audience="job-seeker-api",
        mongodb_url="mongodb://localhost:27017",
        mongodb_db="job_seeker_test",
        rapidapi_key="test-key",
        langgraph_url="http://localhost:2024",
        langgraph_assistant_id="job-seeker-test",
    )


def issue_token(
    private_pem: bytes,
    settings: Settings,
    *,
    overrides: dict[str, Any] | None = None,
    omitted: tuple[str, ...] = (),
    kid: str = "test-key",
) -> str:
    claims: dict[str, Any] = {
        "iss": str(settings.issuer),
        "aud": settings.keycloak_audience,
        "exp": int(time.time()) + 60,
        "sub": "keycloak-user-123",
        "email": "person@example.test",
    }
    claims.update(overrides or {})
    for claim in omitted:
        claims.pop(claim, None)
    return jwt.encode(
        claims,
        private_pem,
        algorithm="RS256",
        headers={"kid": kid},
    )


@pytest.mark.asyncio
async def test_valid_token_uses_and_caches_matching_jwks(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    signing_material: tuple[bytes, dict[str, Any]],
) -> None:
    private_pem, jwk = signing_material
    fetches = 0

    async def fetch_jwks(_: str) -> tuple[dict[str, Any], ...]:
        nonlocal fetches
        fetches += 1
        return (jwk,)

    monkeypatch.setattr(security, "_jwks_cache", {})
    monkeypatch.setattr(security, "_fetch_jwks", fetch_jwks)
    token = issue_token(private_pem, settings)

    first = await security.verify_access_token(token, settings)
    second = await security.verify_access_token(token, settings)

    assert first["sub"] == "keycloak-user-123"
    assert second["email"] == "person@example.test"
    assert fetches == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("overrides", "omitted"),
    [
        ({"iss": "https://wrong-issuer.example.test"}, ()),
        ({"aud": "wrong-audience"}, ()),
        ({"exp": int(time.time()) - 60}, ()),
        ({}, ("iss",)),
        ({}, ("aud",)),
        ({}, ("exp",)),
    ],
)
async def test_invalid_registered_claims_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    signing_material: tuple[bytes, dict[str, Any]],
    overrides: dict[str, Any],
    omitted: tuple[str, ...],
) -> None:
    private_pem, jwk = signing_material

    async def fetch_jwks(_: str) -> tuple[dict[str, Any], ...]:
        return (jwk,)

    monkeypatch.setattr(security, "_jwks_cache", {})
    monkeypatch.setattr(security, "_fetch_jwks", fetch_jwks)
    token = issue_token(
        private_pem,
        settings,
        overrides=overrides,
        omitted=omitted,
    )

    with pytest.raises(security.InvalidAccessTokenError):
        await security.verify_access_token(token, settings)


@pytest.mark.asyncio
async def test_unknown_key_refreshes_cached_jwks_for_rotation(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    signing_material: tuple[bytes, dict[str, Any]],
) -> None:
    private_pem, jwk = signing_material
    rotated_jwk = {**jwk, "kid": "rotated-key"}
    fetches = 0

    async def fetch_rotated_jwks(_: str) -> tuple[dict[str, Any], ...]:
        nonlocal fetches
        fetches += 1
        return (rotated_jwk,)

    monkeypatch.setattr(
        security,
        "_jwks_cache",
        {str(settings.jwks_url): (time.monotonic(), (jwk,))},
    )
    monkeypatch.setattr(security, "_fetch_jwks", fetch_rotated_jwks)
    token = issue_token(private_pem, settings, kid="rotated-key")

    claims = await security.verify_access_token(token, settings)

    assert claims["sub"] == "keycloak-user-123"
    assert fetches == 1


@pytest.mark.asyncio
async def test_unknown_key_is_rejected_after_refresh(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    signing_material: tuple[bytes, dict[str, Any]],
) -> None:
    private_pem, jwk = signing_material
    fetches = 0

    async def fetch_jwks(_: str) -> tuple[dict[str, Any], ...]:
        nonlocal fetches
        fetches += 1
        return (jwk,)

    monkeypatch.setattr(
        security,
        "_jwks_cache",
        {str(settings.jwks_url): (time.monotonic(), (jwk,))},
    )
    monkeypatch.setattr(security, "_fetch_jwks", fetch_jwks)
    token = issue_token(private_pem, settings, kid="unknown-key")

    with pytest.raises(security.InvalidAccessTokenError):
        await security.verify_access_token(token, settings)
    assert fetches == 1


@pytest.mark.asyncio
async def test_jwks_fetch_retrieves_json_and_maps_http_failures(
    monkeypatch: pytest.MonkeyPatch,
    signing_material: tuple[bytes, dict[str, Any]],
) -> None:
    _, jwk = signing_material
    response = httpx.Response(
        status_code=200,
        json={"keys": [jwk]},
        request=httpx.Request("GET", "https://keycloak.example.test/jwks"),
    )

    class FakeAsyncClient:
        def __init__(self, *, timeout: float) -> None:
            assert timeout == security.JWKS_REQUEST_TIMEOUT_SECONDS

        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def get(self, url: str) -> httpx.Response:
            assert url == "https://keycloak.example.test/jwks"
            return response

    monkeypatch.setattr(security.httpx, "AsyncClient", FakeAsyncClient)
    keys = await security._fetch_jwks("https://keycloak.example.test/jwks")
    assert keys == (jwk,)

    response = httpx.Response(
        status_code=503,
        request=httpx.Request("GET", "https://keycloak.example.test/jwks"),
    )
    with pytest.raises(security.KeycloakUnavailableError):
        await security._fetch_jwks("https://keycloak.example.test/jwks")


@pytest.mark.asyncio
async def test_malformed_token_is_rejected_without_fetching_jwks(
    settings: Settings,
) -> None:
    with pytest.raises(security.InvalidAccessTokenError):
        await security.verify_access_token("not-a-jwt", settings)


@pytest.mark.asyncio
async def test_bearer_dependency_returns_typed_claims_and_checks_ownership(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    async def verified_claims(_: str, __: Settings) -> dict[str, Any]:
        return {
            "sub": "keycloak-user-123",
            "email": "person@example.test",
            "aud": "job-seeker-api",
        }

    monkeypatch.setattr(deps, "verify_access_token", verified_claims)
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="valid-token",
    )

    claims = await deps.get_current_user(credentials, settings)

    assert isinstance(claims, UserClaims)
    assert claims.user_id == "keycloak-user-123"
    assert claims.model_dump(by_alias=True)["userId"] == "keycloak-user-123"
    deps.ensure_owner(claims, user_id="keycloak-user-123", email="person@example.test")

    with pytest.raises(HTTPException) as error:
        deps.ensure_owner(claims, email="other@example.test")
    assert error.value.status_code == 403
    with pytest.raises(HTTPException) as user_id_error:
        deps.ensure_owner(claims, user_id="another-user")
    assert user_id_error.value.status_code == 403


@pytest.mark.asyncio
async def test_bearer_dependency_maps_authentication_failures(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    with pytest.raises(HTTPException) as missing:
        await deps.get_current_user(None, settings)
    assert missing.value.status_code == 401

    async def missing_claims(_: str, __: Settings) -> dict[str, Any]:
        return {"sub": "keycloak-user-123"}

    monkeypatch.setattr(deps, "verify_access_token", missing_claims)
    with pytest.raises(HTTPException) as invalid_claims:
        await deps.get_current_user(
            HTTPAuthorizationCredentials(
                scheme="Bearer",
                credentials="signed-token-without-email",
            ),
            settings,
        )
    assert invalid_claims.value.status_code == 401

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="some-token",
    )

    async def unavailable(_: str, __: Settings) -> dict[str, Any]:
        raise security.KeycloakUnavailableError

    monkeypatch.setattr(deps, "verify_access_token", unavailable)
    with pytest.raises(HTTPException) as unavailable_error:
        await deps.get_current_user(credentials, settings)
    assert unavailable_error.value.status_code == 503


def test_bearer_dependency_is_exposed_as_fastapi_security(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    async def verified_claims(_: str, __: Settings) -> dict[str, Any]:
        return {
            "sub": "keycloak-user-123",
            "email": "person@example.test",
        }

    monkeypatch.setattr(deps, "verify_access_token", verified_claims)
    test_app = FastAPI()
    test_app.dependency_overrides[deps.get_settings] = lambda: settings

    @test_app.get("/protected")
    async def protected(
        claims: Annotated[UserClaims, Depends(deps.get_current_user)],
    ) -> dict[str, str]:
        return claims.model_dump(by_alias=True)

    client = TestClient(test_app)
    missing_response = client.get("/protected")
    malformed_response = client.get(
        "/protected",
        headers={"Authorization": "Basic not-a-bearer-token"},
    )
    valid_response = client.get(
        "/protected",
        headers={"Authorization": "Bearer valid-token"},
    )

    assert missing_response.status_code == 401
    assert missing_response.headers["www-authenticate"] == "Bearer"
    assert malformed_response.status_code == 401
    assert valid_response.status_code == 200
    assert valid_response.json()["userId"] == "keycloak-user-123"
    assert "HTTPBearer" in test_app.openapi()["components"]["securitySchemes"]


def test_user_claims_reject_blank_identity() -> None:
    with pytest.raises(ValueError):
        UserClaims.model_validate({"sub": " ", "email": "person@example.test"})
