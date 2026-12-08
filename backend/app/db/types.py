"""Portable column types: native UUID / JSONB on PostgreSQL, CHAR(32) / JSON on SQLite (dev mode).

The models keep calling `UUID(as_uuid=True)` and `JSONB` exactly as before, so the PostgreSQL
schema and the existing Alembic migrations are unchanged.
"""
from sqlalchemy import JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB


def UUID(as_uuid: bool = True):
    return Uuid(as_uuid=as_uuid)


JSONB = JSON().with_variant(PG_JSONB(), "postgresql")
