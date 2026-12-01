import logging

import pytest
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import setup_logging
from app.main import http_exception_handler, request_validation_exception_handler
from app.schemas.common import ErrorResponse, SuccessResponse


def test_settings_derive_keycloak_urls_and_defaults() -> None:
    settings = Settings(
        keycloak_url="https://keycloak.example.test/",
        realm="job-seeker",
        issuer="",
        jwks_url="",
        keycloak_audience="job-seeker-api",
        mongodb_url="mongodb://localhost:27017",
        mongodb_db="job_seeker_test",
        rapidapi_key="test-key",
        langgraph_url="https://langgraph.example.test",
        langgraph_assistant_id="job-seeker",
    )

    assert str(settings.issuer) == "https://keycloak.example.test/realms/job-seeker"
    assert str(settings.jwks_url).endswith(
        "/realms/job-seeker/protocol/openid-connect/certs",
    )
    assert settings.min_resume_score == 0.5


def test_settings_reject_blank_realm_and_audience() -> None:
    base = {
        "keycloak_url": "https://keycloak.example.test",
        "mongodb_url": "mongodb://localhost:27017",
        "mongodb_db": "job_seeker_test",
        "rapidapi_key": "test-key",
        "langgraph_url": "https://langgraph.example.test",
        "langgraph_assistant_id": "job-seeker",
    }

    with pytest.raises(ValidationError):
        Settings(realm=" ", keycloak_audience="job-seeker-api", **base)
    with pytest.raises(ValidationError):
        Settings(realm="job-seeker", keycloak_audience=" ", **base)


def test_settings_reject_out_of_range_minimum_score() -> None:
    with pytest.raises(ValidationError):
        Settings(
            keycloak_url="https://keycloak.example.test",
            realm="job-seeker",
            keycloak_audience="job-seeker-api",
            mongodb_url="mongodb://localhost:27017",
            mongodb_db="job_seeker_test",
            rapidapi_key="test-key",
            langgraph_url="https://langgraph.example.test",
            langgraph_assistant_id="job-seeker",
            min_resume_score=1.1,
        )


def test_setup_logging_sets_requested_level_and_format() -> None:
    setup_logging("DEBUG")

    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert root.handlers
    assert isinstance(root.handlers[0], logging.StreamHandler)


def test_setup_logging_rejects_unknown_level() -> None:
    with pytest.raises(ValueError, match="Invalid logging level"):
        setup_logging("verbose")


@pytest.mark.asyncio
async def test_common_error_and_success_response_shapes() -> None:
    success = SuccessResponse(job_offers=[])
    failure = ErrorResponse(detail="Not found")

    assert success.model_dump() == {"status": "SUCCESS", "job_offers": []}
    assert failure.model_dump() == {"status": "FAILURE", "detail": "Not found"}

    request = Request(
        {"type": "http", "method": "GET", "path": "/api/v1/resource", "headers": []}
    )
    response = await http_exception_handler(
        request,
        HTTPException(status_code=404, detail="Missing"),
    )
    assert response.status_code == 404
    assert response.body == b'{"status":"FAILURE","detail":"Missing"}'


@pytest.mark.asyncio
async def test_request_validation_error_uses_common_error_envelope() -> None:
    request = Request(
        {"type": "http", "method": "GET", "path": "/api/v1/resource", "headers": []}
    )
    exc = RequestValidationError(
        [
            {
                "type": "missing",
                "loc": ("query", "time_range"),
                "msg": "Field required",
                "input": None,
            },
        ]
    )

    response = await request_validation_exception_handler(request, exc)

    assert response.status_code == 400
    assert b"query.time_range" in response.body
    assert b'"status":"FAILURE"' in response.body
