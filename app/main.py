from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException

from app.errors import Problem
from app.routers import analysis, cases, events, replays, rule_sets

app = FastAPI(
    title="Trace | Fintech Compliance Checker",
    version="1.0.0",
    description="Fictional screening mechanics. Synthetic inputs only. No legal or compliance advice.",
)
for module in (events, cases, rule_sets, replays, analysis):
    app.include_router(module.router)


def error(status, code, message, fields=None):
    return JSONResponse(
        {"error": {"code": code, "message": message, "fields": fields or []}}, status_code=status
    )


@app.exception_handler(Problem)
def problem(request: Request, exc: Problem):
    return error(exc.status, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
def invalid(request: Request, exc: RequestValidationError):
    return error(
        422,
        "validation",
        "Check the supplied fields",
        [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()],
    )


@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    return error(exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(Exception)
def failure(request: Request, exc: Exception):
    return error(500, "internal_error", "The request could not be completed")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse("docs/index.html")
