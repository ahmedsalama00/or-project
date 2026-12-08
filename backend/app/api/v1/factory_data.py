import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.factory import FactorySite
from app.schemas.factory_data import DataSave
from app.services import data_service

router = APIRouter(prefix="/api/v1/factories", tags=["factory-data"])


def _check(db, factory_id, entity):
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(404, "Factory not found")
    if entity not in data_service.ENTITIES:
        raise HTTPException(422, f"Unknown entity: {entity}. Valid: {', '.join(data_service.ENTITIES)}")


@router.get("/{factory_id}/data/schema")
def data_schema(factory_id: uuid.UUID, db: Session = Depends(get_db)):
    """Field list per entity (name, type, required, rule) so forms and import templates can be generated."""
    if db.get(FactorySite, factory_id) is None:
        raise HTTPException(404, "Factory not found")
    return data_service.entity_schemas()


@router.post("/{factory_id}/data")
def save_data(factory_id: uuid.UUID, body: DataSave, db: Session = Depends(get_db)):
    """Manual entry. All-or-nothing: if any row is invalid nothing is inserted and the response is
    HTTP 200 {inserted: 0, errors: [{row, field, issue}]} (row-level errors are data, not a transport error)."""
    _check(db, factory_id, body.entity_type)
    return data_service.save_rows(db, factory_id, body.entity_type, body.rows)


@router.get("/{factory_id}/data/{entity}")
def read_data(factory_id: uuid.UUID, entity: str, db: Session = Depends(get_db)):
    _check(db, factory_id, entity)
    return data_service.list_rows(db, factory_id, entity)


@router.delete("/{factory_id}/data/{entity}/{row_id}", status_code=204)
def delete_row(factory_id: uuid.UUID, entity: str, row_id: uuid.UUID, db: Session = Depends(get_db)):
    _check(db, factory_id, entity)
    if not data_service.delete_row(db, factory_id, entity, row_id):
        raise HTTPException(404, "Row not found")


@router.delete("/{factory_id}/data/{entity}", status_code=204)
def clear_entity(factory_id: uuid.UUID, entity: str, db: Session = Depends(get_db)):
    """Delete every row of one table (import wizard 'replace' mode)."""
    _check(db, factory_id, entity)
    data_service.clear_rows(db, factory_id, entity)
