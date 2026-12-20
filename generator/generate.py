"""Fictional entities only. Any resemblance to actual names is coincidental."""

import random
from datetime import UTC, datetime
from pathlib import Path

from app.db import canonical
from app.schemas import KINDS, Event

from .archetypes import ARCHETYPES, offset
from .patterns import inject


def generate(seed=724):
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    events, accounts, truth = [], [], {}
    for i in range(200):
        aid = f"SYN-{i + 1:04}"
        rows = []
        for j in range(25):
            kind = rng.choice(["card_payment", "refund", "withdrawal", "deposit", "transfer"])
            if j == 0:
                kind = "account_opened"
            if j == 14 and i % 5 == 2:
                kind = "dormant_reactivated"
            key = f"{aid}-{j:02}"
            truth[key] = []
            row = dict(
                account_id=aid,
                idempotency_key=key,
                event_type=kind,
                occurred_at=start + offset(i, j, rng),
            )
            if kind in KINDS:
                row.update(
                    amount_cents=rng.randint(10, 245000 if i % 5 == 1 else 90000),
                    currency="USD",
                    direction=KINDS[kind],
                    counterparty_name=rng.choice(
                        ["Demo Luma Finch", "Demo Oriel Vale", "Demo Moss Kite", "Demo Azure Fern"]
                    ),
                )
            rows.append(row)
        inject(i, rows, truth)
        if i % 5 == 2:
            truth[rows[15]["idempotency_key"]].append("dormant_reactivation")
        # Account opening always precedes transactions on the same day.
        rows[0]["occurred_at"] = rows[0]["occurred_at"].replace(hour=0, minute=0)
        accounts.append(
            dict(
                id=aid,
                holder_name=f"Demo household {i + 1:04}",
                opened_at=rows[0]["occurred_at"].isoformat(),
                status="active",
                risk_tier="standard",
                seed_batch=str(seed),
                archetype=ARCHETYPES[i % 5],
            )
        )
        events.extend(Event(**x) for x in rows)
    events.sort(key=lambda e: (e.occurred_at, e.idempotency_key))
    return accounts, events, truth


def files():
    accounts, events, truth = generate()
    return {
        "accounts.json": canonical(accounts),
        "events.jsonl": "\n".join(
            canonical(e.model_dump(mode="json", exclude_none=True)) for e in events
        ),
        "ground_truth.json": canonical(truth),
    }


if __name__ == "__main__":
    for name, data in files().items():
        Path("fixtures", name).write_text(data + "\n")
