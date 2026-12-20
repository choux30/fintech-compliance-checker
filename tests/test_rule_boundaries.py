from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.schemas import KINDS, Event
from app.services.evaluator import TEMPLATES, compile_rules, defaults, evaluate


def ev(kind="transfer", amount=100, age=0, **kw):
    if kind in KINDS:
        kw.update(amount_cents=amount, direction=KINDS[kind])
        kw.setdefault("currency", "USD")
    return Event(
        idempotency_key="SYN-X",
        account_id=kw.pop("account_id", "SYN-0001"),
        event_type=kind,
        occurred_at=datetime(2026, 4, 1, tzinfo=UTC) - timedelta(seconds=age),
        **kw,
    )


def outcome(i, e, h=(), enabled=True):
    rule = defaults()[i]
    rule.enabled = enabled
    row = evaluate(e, h, compile_rules([rule]))[0]
    assert row["reason_text"].strip()
    return row["outcome"]


@pytest.mark.parametrize("i", range(8))
def test_disabled(i):
    assert outcome(i, ev(), enabled=False) == "not_applicable"


@pytest.mark.parametrize("i", range(8))
def test_missing_inputs(i):
    assert outcome(i, ev("address_changed")) == "not_applicable"


@pytest.mark.parametrize("i", range(8))
def test_unknown_parameters(i):
    with pytest.raises(ValidationError):
        list(TEMPLATES.values())[i].Params(typo=True)


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_amount(offset):
    assert outcome(0, ev(amount=200000 + offset)) == ("pass" if offset < 0 else "flag")


@pytest.mark.parametrize("x", [ev("deposit", 300000), ev(currency="EUR", amount=300000)])
def test_direction_currency(x):
    assert outcome(0, x) == "not_applicable"


@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_count(n):
    assert outcome(1, ev("card_payment"), [ev("card_payment")] * (n - 1)) == (
        "flag" if n > 3 else "pass"
    )


@pytest.mark.parametrize("age", [7199, 7200, 7201, -1])
def test_count_edge(age):
    assert outcome(1, ev("card_payment"), [ev("card_payment", age=age)] * 3) == (
        "flag" if 0 <= age <= 7200 else "pass"
    )


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_sum(offset):
    assert outcome(2, ev(amount=150000 + offset), [ev(amount=500000)]) == (
        "pass" if offset < 0 else "flag"
    )


@pytest.mark.parametrize("age", [86399, 86400, 86401])
def test_sum_edge(age):
    assert outcome(2, ev(amount=150000), [ev(amount=500000, age=age)]) == (
        "flag" if age <= 86400 else "pass"
    )


@pytest.mark.parametrize(
    "other",
    [
        ev(amount=600000, currency="EUR"),
        ev(amount=600000, account_id="SYN-0002"),
        ev("deposit", 600000),
    ],
)
def test_no_pooling(other):
    assert outcome(2, ev(amount=150000), [other]) == "pass"


@pytest.mark.parametrize("amount", [144999, 145000, 145001, 149999, 150000, 150001])
def test_band(amount):
    assert outcome(3, ev("deposit", amount), [ev("deposit", 149999)] * 2) == (
        "flag" if 145000 <= amount < 150000 else "pass"
    )


@pytest.mark.parametrize("age", [43199, 43200, 43201])
def test_band_window(age):
    assert outcome(3, ev("deposit", 149999), [ev("deposit", 149999, age)] * 2) == (
        "flag" if age <= 43200 else "pass"
    )


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_gap(offset):
    assert outcome(4, ev(), [ev(age=30 * 86400 + offset)]) == ("pass" if offset < 0 else "flag")


def test_only_first():
    assert outcome(4, ev(), [ev(age=31 * 86400), ev(age=20)]) == "pass"


@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("age", [259199, 259200, 259201])
def test_transfer(offset, age):
    ref = dict(counterparty_account_ref="BEN-AA")
    assert outcome(
        5, ev(amount=120000 + offset, **ref), [ev("beneficiary_added", age=age, **ref)]
    ) == ("flag" if offset > 0 and age <= 259200 else "pass")


@pytest.mark.parametrize(
    "name,kind",
    [("Demo Aster Wisp", "exact"), ("DEMO-ASTER WISP", "normalized"), ("Demo Aster", "none")],
)
def test_list(name, kind):
    r = evaluate(ev(counterparty_name=name), [], compile_rules(defaults()))[6]
    assert r["observed_values"]["match_type"] == kind
    assert r["outcome"] == ("pass" if kind == "none" else "flag")


@pytest.mark.parametrize("age", [21599, 21600, 21601])
@pytest.mark.parametrize("new", [99, 100, 101])
def test_sequence(age, new):
    assert outcome(
        7,
        ev("limit_changed", old_limit_cents=100, new_limit_cents=new),
        [ev("address_changed", age=age)],
    ) == ("flag" if age <= 21600 and new > 100 else "pass")
