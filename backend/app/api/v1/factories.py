import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.factory import FactorySite
from app.schemas.factory import FactoryCreate
from app.services import demo_data, optimization_service, payload_builder as pb
from app import industries

router = APIRouter(prefix="/api/v1/factories", tags=["factories"])


def _out(f: FactorySite) -> dict:
    # both keys on purpose: the first frontend used `id`, the API docs use `factory_id`
    return {"id": str(f.id), "factory_id": str(f.id), "name": f.name, "currency": f.currency, "industry": getattr(f, "industry", None) or "custom",
            "created_at": f.created_at.isoformat() if f.created_at else None}


@router.post("", status_code=201)
def create_factory(body: FactoryCreate, db: Session = Depends(get_db)):
    if body.industry not in industries.PROFILES and body.industry != "custom":
        raise HTTPException(status_code=422, detail=f"Unknown industry '{body.industry}'. Valid: {', '.join(industries.PROFILES)}, custom")
    factory = FactorySite(name=body.name, currency=body.currency, industry=body.industry)
    db.add(factory); db.commit(); db.refresh(factory)
    return _out(factory)


@router.get("")
def list_factories(db: Session = Depends(get_db)):
    return [_out(f) for f in db.scalars(select(FactorySite).order_by(FactorySite.created_at)).all()]


@router.get("/{factory_id}")
def get_factory(factory_id: uuid.UUID, db: Session = Depends(get_db)):
    factory = db.get(FactorySite, factory_id)
    if factory is None:
        raise HTTPException(status_code=404, detail="Factory not found")
    return _out(factory)


@router.post("/{factory_id}/demo-data", status_code=201)
def load_demo_data(factory_id: uuid.UUID, replace: bool = False, db: Session = Depends(get_db)):
    """Onboarding helper: fill the factory with the SYNTHETIC demo dataset (same as the seed script).
    409 if the factory already has data and replace=false."""
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(status_code=404, detail="Factory not found")
    rows = optimization_service.rows_by_entity(db, factory_id)
    if any(rows.values()) and not replace:
        raise HTTPException(status_code=409, detail="Factory already has data. Call with ?replace=true to overwrite.")
    industry = getattr(db.get(FactorySite, factory_id), "industry", None) or "custom"
    out = demo_data.load_into(db, factory_id, replace=replace, industry=industry)
    if out["errors"]:
        raise HTTPException(status_code=422, detail=f"Demo data failed: {out['errors']}")
    return {**out, "industry": industry, "note": "SYNTHETIC demo data — a documented example, not a real factory"}


@router.get("/{factory_id}/summary")
def factory_summary(factory_id: uuid.UUID, db: Session = Depends(get_db)):
    """Dashboard + onboarding checklist: row counts per table, missing tables, run count, last run, next step."""
    factory = db.get(FactorySite, factory_id)
    if factory is None:
        raise HTTPException(status_code=404, detail="Factory not found")
    rows = optimization_service.rows_by_entity(db, factory_id)
    runs = optimization_service.list_runs(db, factory_id)
    comp = pb.completeness(rows)
    done_runs = [r for r in runs if r["status"] == "DONE"]
    if not comp["complete"]:
        next_step = "data"
    elif not done_runs:
        next_step = "review"
    elif len(done_runs) < 2:
        next_step = "scenarios"
    else:
        next_step = "explore"
    return {**_out(factory), **comp, "runs_count": len(runs), "done_runs_count": len(done_runs),
            "last_run": runs[0] if runs else None, "next_step": next_step}
