import base64
import time
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jose import jwt
from testcontainers.community.mongodb import MongoDbContainer

from app.core import security
from app.core.config import Settings


@pytest.fixture(scope="session")
def mongodb_url() -> Generator[str, None, None]:
    try:
        container = MongoDbContainer("mongo:7")
        container.start()
    except Exception as exc:
        pytest.skip(f"Docker is required for MongoDB integration tests: {exc}")

    try:
        yield container.get_connection_url()
    finally:
        container.stop()


@dataclass(frozen=True)
class MockKeycloak:
    private_key: bytes
    jwk: dict[str, Any]
    issuer: str
    audience: str

    def issue_token(
        self,
        *,
        subject: str = "keycloak-user-123",
        email: str = "person@example.test",
        expires_at: int | None = None,
        issuer: str | None = None,
        audience: str | None = None,
    ) -> str:
        claims: dict[str, Any] = {
            "iss": issuer or self.issuer,
            "aud": audience or self.audience,
            "exp": expires_at or int(time.time()) + 60,
            "sub": subject,
            "email": email,
        }
        return jwt.encode(
            claims,
            self.private_key,
            algorithm="RS256",
            headers={"kid": "integration-test-key"},
        )


@pytest.fixture
def mock_keycloak(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[MockKeycloak, None, None]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_numbers = private_key.public_key().public_numbers()

    def encode_integer(value: int) -> str:
        encoded = value.to_bytes((value.bit_length() + 7) // 8, "big")
        return base64.urlsafe_b64encode(encoded).rstrip(b"=").decode("ascii")

    jwk = {
        "kty": "RSA",
        "kid": "integration-test-key",
        "use": "sig",
        "alg": "RS256",
        "n": encode_integer(public_numbers.n),
        "e": encode_integer(public_numbers.e),
    }
    issuer = "https://keycloak.example.test/realms/job-seeker"

    async def fetch_jwks(_: str) -> tuple[dict[str, Any], ...]:
        return (jwk,)

    security._jwks_cache.clear()
    monkeypatch.setattr(security, "_fetch_jwks", fetch_jwks)

    try:
        yield MockKeycloak(
            private_key=private_pem,
            jwk=jwk,
            issuer=issuer,
            audience="job-seeker-api",
        )
    finally:
        security._jwks_cache.clear()


@pytest.fixture
def integration_settings(mongodb_url: str) -> Settings:
    return Settings(
        keycloak_url="https://keycloak.example.test",
        realm="job-seeker",
        issuer="https://keycloak.example.test/realms/job-seeker",
        jwks_url="https://keycloak.example.test/realms/job-seeker/protocol/openid-connect/certs",
        keycloak_audience="job-seeker-api",
        mongodb_url=mongodb_url,
        mongodb_db="job_seeker_integration",
        storage_root="resumes",
        rapidapi_key="test-rapidapi-key",
        langgraph_url="https://langgraph.example.test",
        langgraph_assistant_id="job-seeker",
    )
