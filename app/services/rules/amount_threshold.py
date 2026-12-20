from typing import Literal

from app.schemas import Currency, Money, Strict

from .common import money, result


class Params(Strict):
    limit_cents: Money = 200000
    currency: Currency = "USD"
    direction: Literal["in", "out"] = "out"


def check(e, h, p):
    if not e.amount_cents or (e.currency, e.direction) != (p.currency, p.direction):
        return
    hit = e.amount_cents >= p.limit_cents
    direction = "Inbound" if p.direction == "in" else "Outbound"
    comparison = "at or above" if hit else "below"
    return result(
        hit,
        f"{direction} {money(e.amount_cents, e.currency)} is {comparison} {money(p.limit_cents, p.currency)}.",
        amount_cents=e.amount_cents,
    )
