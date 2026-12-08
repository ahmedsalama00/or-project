import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

CODES = {404: "NOT_FOUND", 409: "CONFLICT", 422: "VALIDATION_ERROR", 503: "AI_UNAVAILABLE"}


def _body(code, message, details=None):
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
            "request_id": str(uuid.uuid4()),
        }
    }


def register_error_handlers(app: FastAPI):
    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(x) for x in e["loc"]), "issue": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_body("VALIDATION_ERROR", f"{len(details)} validation error(s)", details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_handler(request: Request, exc: StarletteHTTPException):
        code = CODES.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(code, str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def unexpected_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content=_body("INTERNAL_ERROR", "Unexpected server error"),
        )