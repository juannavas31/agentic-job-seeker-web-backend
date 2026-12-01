from beanie import Document, Indexed
from pydantic import Field


class Profile(Document):
    user_id: Indexed(str, unique=True) = Field(alias="userId")
    email: Indexed(str, unique=True)
    credit: float | None = None

    class Settings:
        name = "profile"
