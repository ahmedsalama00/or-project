import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.factory import FactorySite
from app.services import data_service, import_service

router = APIRouter(prefix="/api/v1/import", tags=["import"])


@router.get("/template/{entity_type}")
def import_template(entity_type: str):
    """Empty CSV with the exact column names the importer expects ('Download template' in the UI)."""
    if entity_type not in import_service.FIELDS:
        raise HTTPException(422, f"Unknown entity: {entity_type}")
    return Response(content=",".join(import_service.FIELDS[entity_type]) + "\n", media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={entity_type}_template.csv"})


@router.post("/preview")
async def import_preview(file: UploadFile = File(...), entity_type: str = Form(...)):
    """Step 1 of the upload wizard: column mapping + row-level validation errors; nothing is written."""
    if entity_type not in import_service.FIELDS:
        raise HTTPException(422, f"Unknown entity: {entity_type}")
    content = await file.read()
    try:
        return import_service.preview(file.filename, content, entity_type)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.post("/save")
async def import_save(
    factory_id: uuid.UUID = Form(...),
    entity_type: str = Form(...),
    file: UploadFile = File(...),
    replace: bool = Form(False),
    db: Session = Depends(get_db),
):
    """Step 2: validate again (including code references) and insert all-or-nothing.
    replace=true clears the table first. Row errors come back as 200 {inserted:0, errors:[...]}."""
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(404, "Factory not found")
    if entity_type not in import_service.FIELDS:
        raise HTTPException(422, f"Unknown entity: {entity_type}")
    content = await file.read()
    try:
        rows = import_service.rows_from_file(file.filename, content, entity_type)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if replace:
        data_service.clear_rows(db, factory_id, entity_type)
    return data_service.save_rows(db, factory_id, entity_type, rows)
