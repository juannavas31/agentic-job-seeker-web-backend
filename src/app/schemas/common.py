from typing import Literal

from pydantic import BaseModel, ConfigDict


class SuccessResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: Literal["SUCCESS"] = "SUCCESS"


class ErrorResponse(BaseModel):
    status: Literal["FAILURE"] = "FAILURE"
    detail: str
