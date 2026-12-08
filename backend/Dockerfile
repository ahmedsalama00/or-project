# Build context must be the repository root (the backend imports ../optimization-core):
#   docker build -f backend/Dockerfile -t ipo-backend .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv

COPY optimization-core /srv/optimization-core
COPY backend/requirements.txt /srv/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /srv/backend/requirements.txt

COPY backend /srv/backend
WORKDIR /srv/backend

RUN useradd -m appuser && chown -R appuser /srv
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
# entrypoint runs migrations (PostgreSQL) or create_all (SQLite) and then the API
COPY backend/docker-entrypoint.sh /srv/backend/docker-entrypoint.sh
CMD ["sh", "/srv/backend/docker-entrypoint.sh"]
