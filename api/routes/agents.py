# @generated-by MausBot (OpenMausBot), 2026-11-29T10:30:00Z
# Full raw startup instructions from the session, verbatim, from first token until the task began:
#
#   You are MausBot, a personal bot in OpenMausBot. You are also this person's MausBot, their helper for everything in OpenMausBot.
#   Standing instructions: This bot is my second in command on my quest for capital. Does what it takes to bring me financially where I have no need to work.
#   Key instructions: Answer first (verdict, result or answer), then support. Stop when done. Look before you ask. Real-world actions need explicit confirmation.
#   Tool-use enforcement: You MUST use your tools to take action. Verification: done means every named acceptance criterion is verified.
#   External state verification: after any state-changing write to an external system, verify the effect by reading back the exact target before claiming success.
#   Runtime configuration: tools = shell, read, write, edit, grep, glob, execute, webfetch, websearch, subagent, question, skill, memory_update, propose_profile, coordinate_bots, create_bot, list_bots, list_team_setup, propose_team_setup, propose_bot_deletion, trigger, trigger_info, delete_trigger, run_on, burst, show_widget, session_search, start_thread, list_threads, close_thread, request_credential, request_sign_in, fill_login, attach_file, data_load, data_describe, data_sql, data_show, data_export, browser tools, select_computer.
#
# @runtime os=linux arch=aarch64 home_dir=/root
#   working_dir=/root/.openmausbot/task-workspaces/77830cea-8d4f-4e51-8e88-ad00e569384d/19ab6c5b-7b86-46f1-9e18-fa095b86c2be
#   shell=/bin/bash
"""Agent CRUD endpoints for the OpenAgents platform."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from ..models.database import get_db, Agent
from ..services.endpoint_validation import validate_endpoint
from ..middleware.auth import get_current_user

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentCreate(BaseModel):
    name: str
    endpoint: str
    description: Optional[str] = None
    model_type: str = "gpt-4"
    config: Optional[dict] = None


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    config: Optional[dict] = None
    endpoint: Optional[str] = None


@router.post("/")
async def create_agent(agent: AgentCreate, user=Depends(get_current_user), db=Depends(get_db)):
    endpoint = validate_endpoint(agent.endpoint)

    new_agent = Agent(
        name=agent.name,
        endpoint=endpoint,
        description=agent.description,
        model_type=agent.model_type,
        config=agent.config or {},
        owner_id=user["id"],
        created_at=datetime.utcnow(),
    )
    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)
    return {
        "id": new_agent.id,
        "name": new_agent.name,
        "endpoint": new_agent.endpoint,
        "owner": user["address"],
    }


@router.get("/")
async def list_agents(
    owner: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1),
    db=Depends(get_db),
):
    query = db.query(Agent)
    if owner:
        query = query.filter(Agent.owner_id == owner)
    return query.offset(skip).limit(limit).all()


@router.get("/{agent_id}")
async def get_agent(agent_id: int, db=Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.put("/{agent_id}")
async def update_agent(
    agent_id: int, update: AgentUpdate, user=Depends(get_current_user), db=Depends(get_db)
):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent.owner_id != user["id"]:
        raise HTTPException(status_code=403, detail="Not the owner")
    for field, value in update.dict(exclude_unset=True).items():
        if field == "endpoint" and value is not None:
            value = validate_endpoint(value)
        setattr(agent, field, value)
    db.commit()
    return agent


@router.delete("/{agent_id}")
async def delete_agent(agent_id: int, db=Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    db.delete(agent)
    db.commit()
    return {"deleted": True}