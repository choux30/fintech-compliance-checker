from app.schemas import Strict, Window

from .common import result


class Params(Strict):
    gap_days: Window = 30


def check(e, h, p):
    if not e.amount_cents:
        return
    last = max(
        (x.occurred_at for x in h if x.amount_cents and x.occurred_at <= e.occurred_at),
        default=None,
    )
    if last is None:
        return
    gap = e.occurred_at - last
    return result(
        gap.days >= p.gap_days,
        f"{gap.days} full days since the previous payment. Review starts at {p.gap_days} days.",
        gap_seconds=gap.total_seconds(),
        previous=last.isoformat(),
    )
