from fastapi import APIRouter

from app.deps import reader
from app.services import analysis, audit

router = APIRouter(tags=["Evidence"])


@router.get("/analysis/rules")
def stats(auth=reader):
    return analysis.stats(auth[0])


@router.get("/analysis/sweep")
def sweep(version: int = 1, auth=reader):
    return analysis.sweep(auth[0], version)


@router.get("/audit/verify")
def verify(auth=reader):
    return audit.verify(auth[0])
