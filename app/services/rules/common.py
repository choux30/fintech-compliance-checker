from datetime import timedelta
from typing import Literal

from app.schemas import Currency, Kind, Money, Strict, Window


class Rolling(Strict):
    event_type: Kind
    window_hours: Window


Payment = Literal["deposit", "withdrawal", "transfer", "card_payment", "refund"]


class Monetary(Rolling):
    event_type: Payment
    currency: Currency
    limit_cents: Money


def recent(e, history, hours, kind):
    return [
        x
        for x in history
        if x.event_type == kind
        and timedelta(0) <= e.occurred_at - x.occurred_at <= timedelta(hours=hours)
    ]


def result(flag, reason, **values):
    return ("flag" if flag else "pass", reason, values)


def money(cents, currency):
    return f"{currency} {cents // 100:,}.{cents % 100:02d}"
