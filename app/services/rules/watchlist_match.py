from pydantic import Field

from app.schemas import Party, Strict

from .common import result


class Params(Strict):
    names: list[Party] = Field(
        default=["Demo Veyra Quill", "Demo Aster Wisp"], min_length=1, max_length=100
    )
    normalized: bool = Field(default=True, strict=True)


def normalize(s):
    return " ".join(s.lower().replace("-", " ").split())


def check(e, h, p):
    name = e.counterparty_name
    if not name:
        return
    match = (
        "exact"
        if name in p.names
        else "normalized"
        if p.normalized and normalize(name) in map(normalize, p.names)
        else "none"
    )
    return result(
        match != "none",
        f"{name} • fictional list match: {match} ({len(p.names)} entries).",
        name=name,
        match_type=match,
    )
