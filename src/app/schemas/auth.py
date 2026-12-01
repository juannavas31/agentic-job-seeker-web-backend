from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserClaims(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)

    user_id: str = Field(
        validation_alias="sub",
        serialization_alias="userId",
        min_length=1,
    )
    email: str = Field(min_length=1)

    @field_validator("user_id", "email")
    @classmethod
    def reject_blank_identity_claims(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Identity claims must not be blank")
        return value
