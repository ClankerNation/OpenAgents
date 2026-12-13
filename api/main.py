"""FastAPI backend with token validation and introspection.

The backend uses an in‑memory store to keep track of valid access tokens.
Tokens are added via the `/auth/login` endpoint (mocked for tests).
The `/token/introspect` endpoint returns token validity and expiry.
"""

from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timedelta

app = FastAPI(
    title="OpenAgents API",
    description="Off‑chain indexer and agent discovery API for the OpenAgents protocol",
    version="0.1.0",
)

# In‑memory token store
class TokenInfo(BaseModel):
    access_token: str
    expires_at: datetime

TOKENS: dict[str, TokenInfo] = {}

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int

@app.post("/auth/login", response_model=LoginResponse)
async def login(req: LoginRequest):
    # Mock auth: any username/password yields a token
    access = f"access-{req.username}-{datetime.utcnow().timestamp()}"
    refresh = f"refresh-{req.username}-{datetime.utcnow().timestamp()}"
    expires = datetime.utcnow() + timedelta(seconds=60)
    TOKENS[access] = TokenInfo(access_token=access, expires_at=expires)
    return LoginResponse(access_token=access, refresh_token=refresh, expires_in=60)

async def get_current_token(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    token = authorization.split(" ", 1)[1]
    info = TOKENS.get(token)
    if not info or info.expires_at < datetime.utcnow():
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return token

@app.get("/token/introspect")
async def introspect(token: str = Depends(get_current_token)):
    info = TOKENS[token]
    return {
        "active": True,
        "exp": int(info.expires_at.timestamp()),
    }
