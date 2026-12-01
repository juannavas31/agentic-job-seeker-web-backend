from beanie import Document, Indexed
from pydantic import Field


class Resume(Document):
    email: Indexed(str, unique=True)
    resume: str = Field(description="Shared base file name; empty until upload")
    last_updated: str

    class Settings:
        name = "resumes"
