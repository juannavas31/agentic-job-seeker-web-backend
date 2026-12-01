from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db import mongo
from app.main import app
from app.models import Job, Profile, Resume


class FakeMongoClient:
    def __init__(self, url: str) -> None:
        self.url = url
        self.closed = False
        self.database_names: list[str] = []

    def __getitem__(self, name: str) -> tuple[str, str]:
        self.database_names.append(name)
        return ("database", name)

    async def close(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_init_db_registers_documents_and_close_releases_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await mongo.close_db()
    clients: list[FakeMongoClient] = []
    initialized: list[tuple[object, list[type[object]]]] = []

    def create_client(url: str) -> FakeMongoClient:
        client = FakeMongoClient(url)
        clients.append(client)
        return client

    async def initialize_beanie(
        *,
        database: object,
        document_models: list[type[object]],
    ) -> None:
        initialized.append((database, document_models))

    monkeypatch.setattr(mongo, "AsyncMongoClient", create_client)
    monkeypatch.setattr(mongo, "get_settings", lambda: SimpleNamespace(
        mongodb_url="mongodb://localhost:27017",
        mongodb_db="job_seeker",
    ))
    monkeypatch.setattr(mongo, "init_beanie", initialize_beanie)

    await mongo.init_db()
    assert clients[0].url == "mongodb://localhost:27017"
    assert clients[0].database_names == ["job_seeker"]
    assert initialized == [(("database", "job_seeker"), [Profile, Resume, Job])]

    await mongo.close_db()
    assert clients[0].closed


@pytest.mark.asyncio
async def test_init_db_closes_client_and_reraises_on_initialization_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await mongo.close_db()
    clients: list[FakeMongoClient] = []

    def create_client(url: str) -> FakeMongoClient:
        client = FakeMongoClient(url)
        clients.append(client)
        return client

    async def fail_initialization(
        *,
        database: object,
        document_models: list[type[object]],
    ) -> None:
        raise ConnectionError("MongoDB unavailable")

    monkeypatch.setattr(mongo, "AsyncMongoClient", create_client)
    monkeypatch.setattr(mongo, "get_settings", lambda: SimpleNamespace(
        mongodb_url="mongodb://localhost:27017",
        mongodb_db="job_seeker",
    ))
    monkeypatch.setattr(mongo, "init_beanie", fail_initialization)

    with pytest.raises(ConnectionError, match="MongoDB unavailable"):
        await mongo.init_db()

    assert clients[0].closed
    await mongo.close_db()


def test_fastapi_lifespan_initializes_and_closes_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []

    async def initialize_database() -> None:
        events.append("init")

    async def close_database() -> None:
        events.append("close")

    monkeypatch.setattr("app.main.init_db", initialize_database)
    monkeypatch.setattr("app.main.close_db", close_database)

    with TestClient(app):
        assert events == ["init"]

    assert events == ["init", "close"]
