from app.schemas import Currency, Money, Strict, Window

from .common import money, recent, result


class Params(Strict):
    days: Window = 3
    limit_cents: Money = 120000
    currency: Currency = "USD"


def check(e, h, p):
    if (
        e.event_type != "transfer"
        or not e.counterparty_account_ref
        or e.currency != p.currency
        or not e.amount_cents
    ):
        return
    adds = [
        x
        for x in recent(e, h, p.days * 24, "beneficiary_added")
        if x.counterparty_account_ref == e.counterparty_account_ref
    ]
    return result(
        bool(adds) and e.amount_cents > p.limit_cents,
        f"{money(e.amount_cents, e.currency)} to {e.counterparty_account_ref}. Recipient {'was' if adds else 'was not'} added within {p.days} days. Review above {money(p.limit_cents, p.currency)}.",
        recent_add=bool(adds),
        amount_cents=e.amount_cents,
        reference=e.counterparty_account_ref,
    )
