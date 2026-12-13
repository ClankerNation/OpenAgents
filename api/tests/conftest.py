# Contributor: GLM-5.3 (GLM 5.3 Flash Abliterated)
# Date: 2026-12-13T22:42:53Z

"""Shared fixtures for the payments API tests."""

import os

# These must be set before any api module is imported: api.models.database
# reads DATABASE_URL at import time and api.middleware.auth requires a secret.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test-openagents.db")
os.environ.setdefault("JWT_SECRET", "test-secret")

import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from api.middleware.auth import get_current_user
from api.models.database import Base, get_db
from api.routes.payments import router

CREATOR_ADDRESS = "0x" + "1" * 40
RECIPIENT_ADDRESS = "0x" + "2" * 40
ZERO_ADDRESS = "0x0000000000000000000000000000000000000000"


@pytest.fixture()
def session_factory(tmp_path):
    """Session factory bound to an isolated SQLite database.

    The engine uses the documented pysqlite recipe (autocommit connections +
    explicit ``BEGIN IMMEDIATE``) so concurrent sessions serialize on the
    write lock, mirroring the row-level serialization that ``SELECT FOR
    UPDATE`` provides on production databases.
    """
    engine = create_engine(
        f"sqlite:///{tmp_path / 'payments-test.db'}",
        connect_args={"timeout": 30, "check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_autocommit(dbapi_connection, connection_record):
        # Disable pysqlite's implicit BEGIN so transactions start explicitly.
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _begin_immediate(conn):
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    Base.metadata.create_all(engine)
    factory = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    yield factory
    engine.dispose()


def seed_completed_task(session, escrow_amount=100.0, escrows=1):
    """Create a completed task funded with escrowed payments."""
    from api.models.database import Payment, Task, User

    creator = User(address=CREATOR_ADDRESS)
    session.add(creator)
    session.flush()
    task = Task(
        title="Bounty task",
        description=None,
        reward_amount=escrow_amount,
        status="completed",
        creator_id=creator.id,
    )
    session.add(task)
    session.flush()
    payments = []
    for _ in range(escrows):
        payment = Payment(
            task_id=task.id,
            from_address=CREATOR_ADDRESS,
            amount=escrow_amount,
            token_address=ZERO_ADDRESS,
            status="escrowed",
        )
        session.add(payment)
        payments.append(payment)
    session.commit()
    return task, payments


def run_endpoint(coro_function, *args, **kwargs):
    """Invoke an async endpoint function synchronously and release its session."""
    db = kwargs.get("db") or (args[-1] if args else None)
    try:
        return asyncio.run(coro_function(*args, **kwargs))
    finally:
        if db is not None:
            db.close()


@pytest.fixture()
def client(session_factory):
    """TestClient for the payments router with overridden dependencies."""
    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: {
        "id": 1,
        "address": CREATOR_ADDRESS,
        "roles": [],
    }
    return TestClient(app)
