from fastapi import APIRouter

from app.deps import admin, reader
from app.schemas import Draft
from app.services import versions

router = APIRouter(prefix="/rule-sets", tags=["Rules"])


@router.get("")
def index(auth=reader):
    return auth[0].execute("SELECT * FROM rule_sets ORDER BY version").fetchall()


@router.get("/{version}")
def rules(version: int, auth=reader):
    return versions.view(auth[0], version)


@router.post("")
def create(draft: Draft, auth=admin):
    return dict(version=versions.create(auth[0], auth[1], draft))


@router.post("/{version}/activate")
def activate(version: int, auth=admin):
    return versions.activate(auth[0], version, auth[1])
