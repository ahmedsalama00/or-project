"""AI assistant endpoints. Flow:  extract (→ questions)  →  answer (optional, repeatable)  →  confirm  →  POST /optimization-runs {confirmed_input_id}."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.errors import AIUnavailableError
from app.db.session import get_db
from app.models.assistant import AssistantSession
from app.models.factory import FactorySite
from app.schemas.assistant import ExtractRequest, AnswerRequest, ConfirmRequest
from app.services import assistant_service, optimization_service, payload_builder as pb

router = APIRouter(prefix="/api/v1/assistant", tags=["assistant"])


def _view(session: AssistantSession) -> dict:
    ex = dict(session.extracted or {})
    return {"session_id": str(session.id), "factory_id": str(session.factory_id), "state": ex.get("state", "clarifying"),
            "messages": ex.get("messages", []), **{k: v for k, v in ex.items() if k not in ("messages", "state")}}


@router.post("/extract")
def extract(body: ExtractRequest, db: Session = Depends(get_db)):
    factory = db.get(FactorySite, body.factory_id)
    if factory is None:
        raise HTTPException(404, "Factory not found")
    rows = optimization_service.rows_by_entity(db, body.factory_id)
    try:
        ex = assistant_service.run_extraction(body.message, rows, factory.currency)
    except AIUnavailableError as exc:
        raise HTTPException(503, f"AI_UNAVAILABLE: {exc}. Continue with Guided Setup.")
    messages = [{"role": "manager", "text": body.message}, {"role": "assistant", "text": ex["reply"]}]
    if body.session_id:
        prev = db.get(AssistantSession, body.session_id)
        if prev is not None:                                      # merge: keep earlier values, add new ones
            old = dict(prev.extracted or {})
            for k, v in old.get("fields", {}).items():
                if ex["fields"].get(k) is None or ex["fields"][k].get("value") in (None, "") or ex["fields"][k].get("source") == "uploaded_file":
                    if v.get("value") not in (None, ""): ex["fields"][k] = v
            ex["missing_fields"] = [f for f in ex["missing_fields"] if ex["fields"].get(f) is None or ex["fields"][f].get("value") in (None, "")]
            ex["clarification_questions"] = [q for q in ex["clarification_questions"] if q["field"] in ex["missing_fields"]]
            if ex["template"] == "unknown" and old.get("template") != "unknown": ex["template"] = old["template"]
            ex["can_confirm"] = (not ex["missing_fields"]) and ex["template"] == "maximize_profit_v1" and not ex.get("missing_entities")
            ex["reply"] = assistant_service.reply_text(ex); messages[-1]["text"] = ex["reply"]
            messages = old.get("messages", []) + messages
    ex["messages"] = messages; ex["state"] = "ready" if ex.get("can_confirm") else "clarifying"
    session = AssistantSession(factory_id=body.factory_id, message=body.message, extracted=ex)
    db.add(session); db.commit(); db.refresh(session)
    return _view(session)


@router.post("/answer")
def answer(body: AnswerRequest, db: Session = Depends(get_db)):
    session = db.get(AssistantSession, body.session_id)
    if session is None:
        raise HTTPException(404, "Session not found")
    ex = pb.apply_answers(dict(session.extracted or {}), body.answers)
    ex["reply"] = assistant_service.reply_text(ex)
    ex["messages"] = ex.get("messages", []) + [{"role": "manager", "text": ", ".join(f"{k}: {v if not isinstance(v, dict) else v.get('value')}" for k, v in body.answers.items())},
                                                {"role": "assistant", "text": ex["reply"]}]
    ex["state"] = "ready" if ex.get("can_confirm") else "clarifying"
    session.extracted = ex; db.commit(); db.refresh(session)
    return _view(session)


@router.post("/confirm")
def confirm(body: ConfirmRequest, db: Session = Depends(get_db)):
    """Manager confirmed the reviewed values → build the exact optimizer payload and freeze it in the session. No solving here."""
    session = db.get(AssistantSession, body.session_id)
    if session is None:
        raise HTTPException(404, "Session not found")
    ex = pb.apply_answers(dict(session.extracted or {}), body.edited_parameters)
    if ex.get("missing_fields"):
        raise HTTPException(422, "Required fields still missing: " + ", ".join(ex["missing_fields"]))
    overrides = pb.overrides_from_extraction(ex)
    if body.budget is not None: overrides["budget"] = float(body.budget)
    if body.demand_policy in ("must_fulfil", "shortage_allowed"): overrides["demand_policy"] = body.demand_policy
    rows = optimization_service.rows_by_entity(db, session.factory_id)
    comp = pb.completeness(rows)
    if not comp["complete"]:
        raise HTTPException(422, "Factory data incomplete: " + ", ".join(comp["missing_entities"]))
    factory = db.get(FactorySite, session.factory_id)
    payload = pb.build_payload(rows, factory.currency, overrides)
    for fv in ex.get("fields", {}).values(): fv["confirmed"] = True
    ex["state"] = "confirmed"
    session.extracted = ex
    session.confirmed_params = {"edited_parameters": body.edited_parameters, "overrides": overrides, "payload": payload}
    db.commit()
    return {"session_id": str(session.id), "confirmed_input_id": str(session.id), "payload": payload, "model_preview": pb.model_preview(payload)}
