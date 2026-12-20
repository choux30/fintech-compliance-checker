from typing import Literal

from fastapi import APIRouter, Query

from app.deps import reader, writer
from app.schemas import Action, Severity
from app.services import cases

router = APIRouter(prefix="/cases", tags=["Cases"])


@router.get("")
def queue(
    status: Literal["open", "in_review", "cleared", "escalated"] | None = None,
    severity: Severity | None = None,
    after: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    auth=reader,
):
    return cases.queue(auth[0], status, severity, after, limit)


@router.get("/{id}")
def detail(id: int, auth=reader):
    return cases.detail(auth[0], id)


@router.post("/{id}/actions")
def act(id: int, action: Action, auth=writer):
    return cases.act(auth[0], id, action, auth[1])
