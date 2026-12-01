import logging

from beanie import init_beanie
from pymongo import AsyncMongoClient

from app.core.config import get_settings
from app.models import Job, Profile, Resume

logger = logging.getLogger(__name__)

_mongo_client: AsyncMongoClient | None = None


async def init_db() -> None:
    global _mongo_client

    if _mongo_client is not None:
        raise RuntimeError("MongoDB has already been initialized")

    settings = get_settings()
    client = AsyncMongoClient(settings.mongodb_url)
    try:
        await init_beanie(
            database=client[settings.mongodb_db],
            document_models=[Profile, Resume, Job],
        )
    except Exception:
        await client.close()
        logger.exception("Failed to initialize MongoDB and Beanie")
        raise

    _mongo_client = client
    logger.info("MongoDB and Beanie initialized")


async def close_db() -> None:
    global _mongo_client

    client = _mongo_client
    _mongo_client = None
    if client is not None:
        await client.close()
        logger.info("MongoDB connection closed")
