import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.factory import FactorySite
from app.schemas.runs import RunCreate, CompareRequest, ExportRequest
from app.services import optimization_service, run_tools, payload_builder as pb

router = APIRouter(prefix="/api/v1", tags=["optimization-runs"])


@router.post("/optimization-runs", status_code=201)
def create_run(body: RunCreate, db: Session = Depends(get_db)):
    """Validate → snapshot → solve → persist. Returns the full run (same shape as GET)."""
    if db.get(FactorySite, body.factory_id) is None:
        raise HTTPException(404, "Factory not found")
    if not body.confirmed and not body.confirmed_input_id:
        raise HTTPException(422, "Input must be confirmed by the manager (confirmed=true or confirmed_input_id)")
    run_id, _status = optimization_service.create_run(db, body)
    return optimization_service.get_run(db, run_id)


@router.get("/optimization-runs")
def list_runs_query(factory_id: uuid.UUID, db: Session = Depends(get_db)):
    """Bare list of run summaries for one factory (newest first)."""
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(404, "Factory not found")
    return optimization_service.list_runs(db, factory_id)


@router.get("/factories/{factory_id}/optimization-runs")
def list_runs(factory_id: uuid.UUID, db: Session = Depends(get_db)):
    """Same as above, wrapped: {runs: [...]}."""
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(404, "Factory not found")
    return {"runs": optimization_service.list_runs(db, factory_id)}


@router.get("/optimization-runs/{run_id}")
def get_run(run_id: uuid.UUID, db: Session = Depends(get_db)):
    return optimization_service.get_run(db, run_id)


@router.post("/optimization-runs/{run_id}/export", tags=["export"])
def export_run(run_id: uuid.UUID, body: Optional[ExportRequest] = None, db: Session = Depends(get_db)):
    body = body or ExportRequest()
    if body.format != "csv":
        raise HTTPException(422, "Only csv is supported for now")
    run = optimization_service.get_run(db, run_id)
    return Response(content="\ufeff" + run_tools.export_csv(run), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=run_{run_id}.csv"})


@router.post("/scenarios/compare", tags=["scenarios"])
def compare(body: CompareRequest, db: Session = Depends(get_db)):
    runs = [optimization_service.get_run(db, rid) for rid in body.run_ids]
    return run_tools.compare(runs)


@router.get("/factories/{factory_id}/payload", tags=["factory-data"])
def factory_payload(factory_id: uuid.UUID, db: Session = Depends(get_db)):
    """The exact optimizer input built from the stored tables (what Review & Confirm shows) + model preview."""
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(404, "Factory not found")
    rows = optimization_service.rows_by_entity(db, factory_id)
    comp = pb.completeness(rows)
    payload = optimization_service.build_payload_for_factory(db, factory_id)
    return {"payload": payload, **comp, "model_preview": pb.model_preview(payload) if comp["complete"] else None}
