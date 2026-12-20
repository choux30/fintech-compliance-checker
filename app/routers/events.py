from typing import Annotated

from fastapi import APIRouter, Body

from app.deps import reader, writer
from app.schemas import Event
from app.services import ingestion

router = APIRouter(prefix="/events", tags=["Events"])


@router.post("")
def post(event: Event, auth=writer):
    c, actor = auth
    return ingestion.ingest(c, [event], actor)[0]


@router.post("/batch")
def batch(events: Annotated[list[Event], Body(min_length=1, max_length=5000)], auth=writer):
    c, actor = auth
    return ingestion.ingest(c, events, actor)


@router.get("/{id}")
def get(id: int, auth=reader):
    return ingestion.get(auth[0], id)
