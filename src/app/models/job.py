from typing import Literal
from uuid import UUID, uuid4

from beanie import Document, Indexed
from pydantic import Field, field_validator


class Job(Document):
    job_offer_id: Indexed(str, unique=True) = Field(
        default_factory=lambda: str(uuid4()),
    )
    email: Indexed(str)
    role_search_string: Indexed(str)
    search_location: Indexed(str)
    role_title: str
    company: str
    location: str
    presence: Literal["on-site", "hybrid", "remote", "unknown"]
    published_date: str
    description: bytes
    employees: int | None = Field(default=None, ge=0)
    salary_range: str | None = None
    score: float = Field(ge=0.0, le=1.0)
    adapted_resume: str | None = None
    time_stamp: Indexed(str)

    class Settings:
        name = "jobs"

    @field_validator("job_offer_id")
    @classmethod
    def validate_job_offer_id(cls, value: str) -> str:
        return str(UUID(value))
