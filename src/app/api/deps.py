import logging
from typing import Annotated, Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.security import (
    InvalidAccessTokenError,
    KeycloakUnavailableError,
    verify_access_token,
)
from app.schemas.auth import UserClaims

logger = logging.getLogger(__name__)
_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer_scheme),
    ],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserClaims:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims: dict[str, Any] = await verify_access_token(
            credentials.credentials,
            settings,
        )
    except InvalidAccessTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except KeycloakUnavailableError as exc:
        logger.warning("Keycloak authentication service is unavailable", exc_info=exc)
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable",
        ) from exc

    try:
        return UserClaims.model_validate(claims)
    except ValidationError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def ensure_owner(
    claims: UserClaims,
    *,
    user_id: str | None = None,
    email: str | None = None,
) -> None:
    if user_id is None and email is None:
        raise ValueError("At least one owner identity must be provided")

    if (
        (user_id is not None and user_id != claims.user_id)
        or (email is not None and email != claims.email)
    ):
        raise HTTPException(
            status_code=403,
            detail="Resource owner does not match authenticated user",
        )
