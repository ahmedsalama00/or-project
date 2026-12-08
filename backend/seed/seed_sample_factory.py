"""Create the synthetic demo factory and fill all nine tables.

    cd backend && python -m seed.seed_sample_factory

Uses the same dataset as POST /api/v1/factories/{id}/demo-data (app/services/demo_data.py).
SQLite mode creates the tables automatically; on PostgreSQL run `alembic upgrade head` first.
"""
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.factory import FactorySite
import sys
from app.services.demo_data import DATA, DEMO_FACTORY_NAME, load_into
INDUSTRY = sys.argv[1] if len(sys.argv) > 1 else None   # python seed/seed_sample_factory.py steel|perfume

__all__ = ["DATA", "main"]   # DATA re-exported for tests


def main():
    if settings.is_sqlite or settings.AUTO_CREATE_TABLES:
        from app.main import _create_tables
        _create_tables()
    db = SessionLocal()
    try:
        factory = FactorySite(name=(f"{INDUSTRY.title()} demo (synthetic)" if INDUSTRY else DEMO_FACTORY_NAME), currency="EGP", industry=INDUSTRY or "custom")
        db.add(factory)
        db.commit()
        db.refresh(factory)
        out = load_into(db, factory.id, industry=INDUSTRY)
        for entity, n in out["inserted"].items():
            print(f"{entity:10s} inserted {n}")
        if out["errors"]:
            print("FAILED:", out["errors"])
            return
        print("DONE. factory_id =", factory.id)
        print(f"Frontend: http://localhost:3000/f/{factory.id}   API docs: http://localhost:8000/docs")
    finally:
        db.close()


if __name__ == "__main__":
    main()
