from typing import Literal

from app.schemas import Strict, Window

from .common import recent, result


class Params(Strict):
    preceding: Literal["address_changed", "beneficiary_added", "dormant_reactivated"] = (
        "address_changed"
    )
    window_hours: Window = 6


def check(e, h, p):
    if e.event_type != "limit_changed" or not e.old_limit_cents or not e.new_limit_cents:
        return
    n = len(recent(e, h, p.window_hours, p.preceding))
    return result(
        n > 0 and e.new_limit_cents > e.old_limit_cents,
        f"Limit changed from {e.old_limit_cents:,} to {e.new_limit_cents:,} cents. Prior {p.preceding.replace('_', ' ')} events within {p.window_hours}h: {n}.",
        old=e.old_limit_cents,
        new=e.new_limit_cents,
        count=n,
    )
