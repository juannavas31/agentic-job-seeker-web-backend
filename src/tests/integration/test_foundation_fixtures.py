from typing import Any

import pytest
from pymongo import AsyncMongoClient

from app.core import security
from app.core.config import Settings


@pytest.mark.asyncio
async def test_mongodb_container_fixture_accepts_connections(
    mongodb_url: str,
) -> None:
    client = AsyncMongoClient(mongodb_url)
    try:
        result = await client.admin.command("ping")
        assert result["ok"] == 1.0
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_mock_keycloak_fixture_issues_verifiable_tokens(
    mock_keycloak: Any,
) -> None:
    token = mock_keycloak.issue_token()
    settings = Settings(
        keycloak_url="https://keycloak.example.test",
        realm="job-seeker",
        issuer="https://keycloak.example.test/realms/job-seeker",
        jwks_url="https://keycloak.example.test/realms/job-seeker/protocol/openid-connect/certs",
        keycloak_audience="job-seeker-api",
        mongodb_url="mongodb://localhost:27017",
        mongodb_db="job_seeker_integration",
        rapidapi_key="test-rapidapi-key",
        langgraph_url="https://langgraph.example.test",
        langgraph_assistant_id="job-seeker",
    )

    claims = await security.verify_access_token(token, settings)

    assert claims["sub"] == "keycloak-user-123"
    assert claims["email"] == "person@example.test"
