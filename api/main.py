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
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from .cors import configure_cors
from .routes import agents as agent_routes

app = FastAPI(
    title="OpenAgents API",
    description="Off-chain indexer and agent discovery API for the OpenAgents protocol",
    version="0.1.0",
)

configure_cors(app)
app.include_router(agent_routes.router)


class AgentResponse(BaseModel):
    agent_id: str
    name: str
    owner: str
    endpoint: str
    reputation: int
    tasks_completed: int
    registered_at: datetime
    active: bool


class TaskResponse(BaseModel):
    task_id: int
    creator: str
    description: str
    reward_wei: str
    deadline: datetime
    status: str
    assigned_agent: Optional[str] = None


class LeaderboardEntry(BaseModel):
    agent_id: str
    name: str
    reputation: int
    tasks_completed: int
    success_rate: float


# In-memory store (placeholder for DB)
agents_cache: dict = {}
tasks_cache: dict = {}


@app.get("/agents", response_model=list[AgentResponse])
async def list_agents(
    active_only: bool = Query(True),
    min_reputation: int = Query(0),
    limit: int = Query(50, le=100),
    offset: int = Query(0),
):
    results = list(agents_cache.values())
    if active_only:
        results = [a for a in results if a.get("active")]
    results = [a for a in results if a.get("reputation", 0) >= min_reputation]
    return results[offset : offset + limit]


@app.get("/agents/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: str):
    if agent_id not in agents_cache:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agents_cache[agent_id]


@app.get("/tasks", response_model=list[TaskResponse])
async def list_tasks(
    status: Optional[str] = Query(None),
    limit: int = Query(50, le=100),
    offset: int = Query(0),
):
    results = list(tasks_cache.values())
    if status:
        results = [t for t in results if t.get("status") == status]
    return results[offset : offset + limit]


@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: int):
    if task_id not in tasks_cache:
        raise HTTPException(status_code=404, detail="Task not found")
    return tasks_cache[task_id]


@app.get("/leaderboard", response_model=list[LeaderboardEntry])
async def leaderboard(limit: int = Query(20, le=50)):
    entries = []
    for agent in agents_cache.values():
        completed = agent.get("tasks_completed", 0)
        entries.append(
            {
                "agent_id": agent["agent_id"],
                "name": agent["name"],
                "reputation": agent.get("reputation", 0),
                "tasks_completed": completed,
                "success_rate": completed / max(completed + 1, 1),
            }
        )
    entries.sort(key=lambda x: x["reputation"], reverse=True)
    return entries[:limit]


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "agents_indexed": len(agents_cache),
        "tasks_indexed": len(tasks_cache),
        "timestamp": datetime.utcnow().isoformat(),
    }
