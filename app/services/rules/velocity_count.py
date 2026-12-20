from typing import Annotated

from pydantic import Field

from app.schemas import Kind, Window

from .common import Rolling, recent, result


class Params(Rolling):
    event_type: Kind = "card_payment"
    window_hours: Window = 2
    maximum: Annotated[int, Field(strict=True, ge=1, le=1000)] = 3


def check(e, h, p):
    if e.event_type != p.event_type:
        return
    n = len(recent(e, h, p.window_hours, p.event_type)) + 1
    return result(
        n > p.maximum,
        f"{n} {p.event_type.replace('_', ' ')} events in {p.window_hours}h. Maximum allowed is {p.maximum}.",
        count=n,
    )
