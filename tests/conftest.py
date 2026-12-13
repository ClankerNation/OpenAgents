import asyncio
import os
import tempfile
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.main import app
from api.models.database import Base, get_db

# Create a temporary SQLite database for testing
@pytest.fixture(scope="session")
def db_url() -> str:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield f"sqlite+pysqlite:///{path}"
    os.remove(path)

@pytest.fixture(scope="session")
def engine(db_url):
    return create_engine(db_url, connect_args={"check_same_thread": False})

@pytest.fixture(scope="session")
def tables(engine):
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)

@pytest.fixture
def db_session(engine, tables):
    """Provides a SQLAlchemy session tied to the temporary DB."""
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

# Override the FastAPI dependency to use the test DB session
@pytest_asyncio.fixture
async def client(db_session) -> AsyncGenerator[TestClient, None]:
    async def get_test_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = get_test_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

# Helper to create a dummy user and task directly in the DB
@pytest.fixture
def seed_data(db_session):
    from api.models.database import User, Task

    # Create a user
    user = User(id=1, address="0xUserAddress", username="tester")
    db_session.add(user)
    db_session.flush()

    # Create a task owned by the user
    task = Task(id=1, creator_id=user.id, title="Test Task", description="", reward=100.0)
    db_session.add(task)
    db_session.commit()
    return {"user": user, "task": task}
