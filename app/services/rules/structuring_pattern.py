from typing import Annotated

from pydantic import Field, model_validator

from app.schemas import Currency, Money, Window

from .common import Monetary, Payment, money, recent, result


class Params(Monetary):
    event_type: Payment = "deposit"
    window_hours: Window = 12
    currency: Currency = "USD"
    limit_cents: Money = 150000
    band_cents: Money = 5000
    minimum: Annotated[int, Field(strict=True, ge=2, le=1000)] = 3

    @model_validator(mode="after")
    def valid_band(self):
        if self.band_cents >= self.limit_cents:
            raise ValueError("Band must be smaller than limit")
        return self


def check(e, h, p):
    if e.event_type != p.event_type or e.currency != p.currency or not e.amount_cents:
        return
    lo = p.limit_cents - p.band_cents

    def inside(x):
        return x.currency == p.currency and lo <= (x.amount_cents or 0) < p.limit_cents

    n = sum(inside(x) for x in [*recent(e, h, p.window_hours, p.event_type), e])
    return result(
        inside(e) and n >= p.minimum,
        f"{n} payments from {money(lo, p.currency)} up to but below {money(p.limit_cents, p.currency)} in {p.window_hours}h. Requires {p.minimum} including this payment of {money(e.amount_cents, p.currency)}.",
        count=n,
        current_in_band=inside(e),
    )
