"""AI Agent endpoint: text in, message plus allowlisted UI actions out. Read-only on the database."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agent.engine import AgentEngine
from app.agent.schemas import AgentRequest, AgentResponse
from app.core.api_key_auth import require_api_key
from app.core.database import get_db

agent = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(require_api_key)])


@agent.post("/chat", response_model=AgentResponse, response_model_by_alias=True)
def chat(body: AgentRequest, db: Session = Depends(get_db)) -> AgentResponse:
    return AgentEngine(db).respond(body)
