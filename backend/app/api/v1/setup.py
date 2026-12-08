"""Factory Setup from conversation — build/update the whole factory model by talking to the assistant.

    POST /assistant/setup                      {factory_id, message, session_id?}   -> draft view (tables, questions, reply)
    POST /assistant/setup/{sid}/answer         {answers: {path: value}}             -> draft view
    PUT  /assistant/setup/{sid}/draft          {draft: FactoryDraft}                -> draft view (tables edited in the UI)
    POST /assistant/setup/{sid}/commit?replace=true&run=true
                                               -> writes the nine tables, optionally creates the first run
    GET  /assistant/setup/{sid}                -> draft view
    GET  /assistant/templates                  -> the decision templates the engine supports

The factory's industry (perfume / steel / custom) is resolved from the factory row: it adds the industry glossary to the
extractor, a hint/example to every open question, sanity warnings, and the 'other weekly limits?' question (resources).
"""
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.errors import AIUnavailableError
from app.db.session import get_db
from app.models.assistant import AssistantSession
from app.models.factory import FactorySite
from app.schemas.runs import RunCreate
from app.services import optimization_service, run_tools, setup_service
from app import industries


def _ind(db, factory_id):
    f = db.get(FactorySite, factory_id)
    return industries.get(getattr(f, "industry", None)) if f else None

router = APIRouter(prefix="/api/v1/assistant", tags=["assistant-setup"])


class SetupMessage(BaseModel):
    factory_id: uuid.UUID
    message: str = Field(min_length=1)
    session_id: Optional[uuid.UUID] = None


class SetupAnswers(BaseModel):
    answers: dict[str, Any]


class SetupDraft(BaseModel):
    draft: dict[str, Any]


def _session(db, sid) -> AssistantSession:
    s = db.get(AssistantSession, sid)
    if s is None or (s.extracted or {}).get("kind") != "setup":
        raise HTTPException(404, "Setup session not found")
    return s


@router.get("/templates")
def templates():
    return [{"id": k, "description": v, "default_policy": "must_fulfil" if k in ("minimize_cost_v1", "meet_demand_v1") else "shortage_allowed"} for k, v in run_tools.TEMPLATES.items()]


@router.post("/setup")
def setup_message(body: SetupMessage, db: Session = Depends(get_db)):
    if db.get(FactorySite, body.factory_id) is None:
        raise HTTPException(404, "Factory not found")
    session = db.get(AssistantSession, body.session_id) if body.session_id else None
    if session is None:
        session = AssistantSession(factory_id=body.factory_id, message=body.message, extracted={"kind": "setup"})
        db.add(session); db.commit(); db.refresh(session)
    ind = _ind(db, body.factory_id)
    try:
        setup_service.step_message(session, body.message, ind)
    except AIUnavailableError as exc:
        raise HTTPException(503, f"AI_UNAVAILABLE: {exc}")
    db.commit(); db.refresh(session)
    return setup_service.view(session, ind)


@router.get("/setup/{sid}")
def setup_get(sid: uuid.UUID, db: Session = Depends(get_db)):
    s = _session(db, sid)
    return setup_service.view(s, _ind(db, s.factory_id))


@router.post("/setup/{sid}/answer")
def setup_answer(sid: uuid.UUID, body: SetupAnswers, db: Session = Depends(get_db)):
    s = _session(db, sid); ind = _ind(db, s.factory_id)
    try:
        setup_service.step_answers(s, body.answers, ind)
    except AIUnavailableError as exc:
        raise HTTPException(503, f"AI_UNAVAILABLE: {exc}")
    db.commit(); db.refresh(s)
    return setup_service.view(s, ind)


@router.put("/setup/{sid}/draft")
def setup_put_draft(sid: uuid.UUID, body: SetupDraft, db: Session = Depends(get_db)):
    s = _session(db, sid); ind = _ind(db, s.factory_id)
    try:
        setup_service.replace_draft(s, body.draft, ind)
    except Exception as exc:  # pydantic ValidationError -> 422 with message
        raise HTTPException(422, f"Invalid draft: {exc}")
    db.commit(); db.refresh(s)
    return setup_service.view(s, ind)


@router.post("/setup/{sid}/commit")
def setup_commit(sid: uuid.UUID, replace: bool = True, run: bool = True, scenario_name: str = "From conversation", db: Session = Depends(get_db)):
    s = _session(db, sid)
    factory = db.get(FactorySite, s.factory_id)
    out = setup_service.commit(db, s, factory, replace=replace, industry=industries.get(getattr(factory, "industry", None)))
    if not out["ok"]:
        raise HTTPException(422, "Draft is not complete or not valid: " + "; ".join(f"{e['entity']}.{e['field']}: {e['issue']}" for e in out["errors"][:5]))
    result = {"ok": True, "inserted": out["inserted"], "factory_id": str(factory.id), "template": out["template"], "demand_policy": out["demand_policy"]}
    if run:
        body = RunCreate(factory_id=factory.id, confirmed=True, scenario_name=scenario_name, template=out["template"], overrides={"demand_policy": out["demand_policy"]})
        run_id, _ = optimization_service.create_run(db, body)
        ex = dict(s.extracted or {}); ex["committed_run_id"] = str(run_id); s.extracted = ex; db.commit()
        result["run"] = optimization_service.get_run(db, run_id)
    return result
