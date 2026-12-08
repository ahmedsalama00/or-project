"""Optimization orchestrator (P2 side): factory tables -> payload -> snapshot -> optcore (P1) -> persist.

Thin SQLAlchemy layer; all logic lives in payload_builder.py / run_tools.py (pure, unit-tested).
"""
from __future__ import annotations
from datetime import datetime
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assistant import AssistantSession
from app.models.factory import FactorySite
from app.models.runs import OptimizationRun, OptimizationInput, OptimizationResult
from app.schemas.runs import RunCreate
from app.services import data_service, payload_builder as pb, run_tools

SCHEMA_VERSION = "1.1"


def rows_by_entity(db: Session, factory_id) -> dict[str, list[dict]]:
    return {e: data_service.list_rows(db, factory_id, e) for e in data_service.ENTITIES}


def build_payload_for_factory(db: Session, factory_id, overrides: dict | None = None) -> dict:
    f = db.get(FactorySite, factory_id)
    return pb.build_payload(rows_by_entity(db, factory_id), f.currency if f else "EGP", overrides)


def create_run(db: Session, body: RunCreate):
    """Resolve the input (confirmed AI session | explicit payload | factory data + overrides), validate it against
    the optimizer schema, snapshot it, solve, persist. Solver problems never raise: the run becomes FAILED."""
    source = "manual"
    overrides = dict(body.overrides or {})
    if body.template and "template" not in overrides:
        overrides["template"] = body.template
    if body.confirmed_input_id:
        s = db.get(AssistantSession, body.confirmed_input_id)
        if s is None or not s.confirmed_params or "payload" not in s.confirmed_params:
            raise HTTPException(422, "Session is not confirmed yet (call /assistant/confirm first)")
        payload = pb.apply_overrides(dict(s.confirmed_params["payload"]), overrides); source = "ai_assistant"
    elif body.payload and "products" in body.payload:
        payload = pb.apply_overrides(dict(body.payload), overrides)
    else:
        rows = rows_by_entity(db, body.factory_id)
        comp = pb.completeness(rows)
        if not comp["complete"]:
            raise HTTPException(422, "Factory data incomplete: " + ", ".join(comp["missing_entities"]))
        f = db.get(FactorySite, body.factory_id)
        payload = pb.build_payload(rows, f.currency, overrides); source = "guided"
    try:
        inp = run_tools.validate_payload(payload)
    except ValidationError as exc:
        raise HTTPException(422, "Optimization input invalid: " + "; ".join(e.get("msg", "") for e in exc.errors()))
    payload = inp.model_dump()

    run = OptimizationRun(factory_id=body.factory_id, template=inp.template, model_version=run_tools.MODEL_VERSION, status="RUNNING")
    db.add(run); db.commit(); db.refresh(run); run_id = run.id
    db.add(OptimizationInput(run_id=run_id, schema_version=SCHEMA_VERSION,
                             payload={**payload, "_meta": {"scenario_name": body.scenario_name, "method": body.method, "source": source}}))
    db.commit()
    try:
        result = run_tools.solve(payload, method=body.method)
        db.add(OptimizationResult(run_id=run_id, solver_status=result["status"], objective_value=result.get("objective_value"),
                                  result=result, solve_time_ms=result.get("solve_time_ms")))
        status = "DONE"
    except Exception as exc:
        db.rollback()
        db.add(OptimizationResult(run_id=run_id, solver_status="ERROR", objective_value=None, result={"status": "ERROR", "error": str(exc)}))
        status = "FAILED"
    db.get(OptimizationRun, run_id).status = status
    db.commit()
    return run_id, status


def get_run(db: Session, run_id) -> dict:
    run = db.get(OptimizationRun, run_id)
    if run is None:
        raise HTTPException(404, "Run not found")
    res = db.scalars(select(OptimizationResult).where(OptimizationResult.run_id == run_id)).first()
    inp = db.scalars(select(OptimizationInput).where(OptimizationInput.run_id == run_id)).first()
    payload = dict(inp.payload) if inp else {}
    meta = payload.pop("_meta", {}) if payload else {}
    result = dict(res.result) if res else None
    return {"run_id": str(run.id), "factory_id": str(run.factory_id), "status": run.status, "template": run.template, "model_version": run.model_version,
            "scenario_name": meta.get("scenario_name", ""), "method": (result or {}).get("method") or meta.get("method"), "input_source": meta.get("source"),
            "created_at": run.created_at.isoformat() if isinstance(run.created_at, datetime) else str(run.created_at),
            "solver_status": res.solver_status if res else None, "solve_time_ms": res.solve_time_ms if res else None,
            "objective_value": float(res.objective_value) if res and res.objective_value is not None else None,
            "result": result, "input": payload or None, "ortools_available": run_tools.ORTOOLS_AVAILABLE}


def list_runs(db: Session, factory_id) -> list[dict]:
    runs = db.scalars(select(OptimizationRun).where(OptimizationRun.factory_id == factory_id).order_by(OptimizationRun.created_at.desc())).all()
    return [run_tools.summarize(get_run(db, r.id)) for r in runs]
