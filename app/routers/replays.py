from fastapi import APIRouter

from app.deps import reader, writer
from app.schemas import Replay
from app.services import replay

router = APIRouter(prefix="/replays", tags=["Replays"])


@router.post("")
def run(request: Replay, auth=writer):
    return dict(id=replay.run(auth[0], request.baseline, request.candidate))


@router.get("/{id}")
def report(id: int, auth=reader):
    return replay.report(auth[0], id)
