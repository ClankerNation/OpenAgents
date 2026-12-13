import asyncio
import time
import pytest
from sdk.src.auth.session import SessionManager

# Mock auth server using httpx
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.main import app as api_app

client = TestClient(api_app)

@pytest.fixture
def session_manager():
    sm = SessionManager.getInstance("http://testserver")
    return sm

async def mock_refresh(sm: SessionManager):
    # Simulate server refresh endpoint
    resp = client.post("/auth/login", json={"username": "test", "password": "pw"})
    data = resp.json()
    sm.setToken({
        "accessToken": data["access_token"],
        "refreshToken": data["refresh_token"],
        "expiresAt": int(time.time() * 1000) + data["expires_in"] * 1000,
    })

@pytest.mark.asyncio
async def test_token_lifecycle(session_manager):
    sm = session_manager
    await mock_refresh(sm)
    token1 = await sm.getAccessToken()
    assert token1.startswith("access-")
    # Fast forward to just before expiry
    sm.token["expiresAt"] = int(time.time() * 1000) + 10_000
    token2 = await sm.getAccessToken()
    assert token2 == token1  # still same until expiry
    # Force expiry
    sm.token["expiresAt"] = int(time.time() * 1000) - 1
    token3 = await sm.getAccessToken()
    assert token3 != token1

@pytest.mark.asyncio
async def test_concurrent_refresh(session_manager):
    sm = session_manager
    await mock_refresh(sm)
    # Force expiry
    sm.token["expiresAt"] = int(time.time() * 1000) - 1
    # Trigger multiple concurrent refreshes
    results = await asyncio.gather(
        sm.getAccessToken(),
        sm.getAccessToken(),
        sm.getAccessToken(),
    )
    assert all(r == results[0] for r in results)
