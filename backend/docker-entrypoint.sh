#!/bin/sh
# Production entrypoint: migrate, optionally seed, then serve.
set -e
cd /srv/backend

case "${DATABASE_URL:-sqlite:///./dev.db}" in
  sqlite*) echo "[entrypoint] SQLite mode - tables are created by the app at startup" ;;
  *)       echo "[entrypoint] running alembic upgrade head"; alembic upgrade head ;;
esac

if [ "${SEED_DEMO_FACTORY:-false}" = "true" ]; then
  python - <<'PY'
from app.db.session import SessionLocal
from app.models.factory import FactorySite
from app.services.demo_data import DEMO_FACTORY_NAME
from sqlalchemy import select
from app.main import _create_tables
_create_tables()
db = SessionLocal()
exists = db.scalars(select(FactorySite).where(FactorySite.name == DEMO_FACTORY_NAME)).first()
db.close()
if exists:
    print("[entrypoint] demo factory already present:", exists.id)
else:
    from seed.seed_sample_factory import main
    main()
PY
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${WEB_CONCURRENCY:-2}" --proxy-headers --forwarded-allow-ips="*"
