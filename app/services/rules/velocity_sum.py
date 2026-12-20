from app.schemas import Currency, Money, Window

from .common import Monetary, Payment, money, recent, result


class Params(Monetary):
    event_type: Payment = "transfer"
    window_hours: Window = 24
    currency: Currency = "USD"
    limit_cents: Money = 650000


def check(e, h, p):
    if e.event_type != p.event_type or e.currency != p.currency or not e.amount_cents:
        return
    amounts = [
        x.amount_cents
        for x in recent(e, h, p.window_hours, p.event_type)
        if x.currency == p.currency and x.amount_cents
    ]
    total = sum(amounts) + e.amount_cents
    return result(
        total >= p.limit_cents,
        f"{len(amounts) + 1} {p.event_type} event(s) totaled {money(total, p.currency)} in {p.window_hours}h. Limit is {money(p.limit_cents, p.currency)}.",
        total_cents=total,
        count=len(amounts) + 1,
    )
