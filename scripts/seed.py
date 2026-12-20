import json
from pathlib import Path

from app.db import connect, jsonb, lock
from app.schemas import Action, Draft
from app.services import audit, cases, ingestion, replay, versions


def seed(c):
    lock(c)
    if c.execute("SELECT 1 FROM rule_sets").fetchone():
        print("Already initialized. Preserving existing records.")
        return
    who = "demo-seed"
    v = versions.create(c, who)
    versions.activate(c, v, who)
    accounts = json.loads(Path("fixtures/accounts.json").read_text())
    with c.cursor() as cur:
        cur.executemany(
            """INSERT INTO accounts VALUES(%(id)s,%(holder_name)s,%(opened_at)s,
          %(status)s,%(risk_tier)s,%(seed_batch)s,%(archetype)s)""",
            accounts,
        )
    audit.record(c, "batch", "724", "accounts", who, {"count": len(accounts)})
    events = replay.corpus(c, "fixtures/events.jsonl")
    results = ingestion.ingest(c, events, who)
    truth = json.loads(Path("fixtures/ground_truth.json").read_text())
    with c.cursor() as cur:
        cur.executemany(
            "INSERT INTO labels VALUES(%s,%s)",
            [(key, jsonb(value)) for key, value in truth.items()],
        )
    audit.record(c, "batch", "724", "labels", who, {"count": len(truth)})
    targets = {
        r["case_id"]
        for e, r in zip(events, results, strict=True)
        if set(r["flags"]) & set(truth[e.idempotency_key])
    }
    for i, row in enumerate(cases.queue(c, limit=5000)):
        cid = row["id"]
        if i % 4 == 0:
            continue
        cases.act(c, cid, Action(action="assign", assignee="Desk-" + ("ABC"[i % 3])), who)
        if i % 4 == 1:
            cases.act(
                c,
                cid,
                Action(
                    action="note",
                    reason="Compare the flagged inputs with the account timeline before deciding.",
                ),
                "demo-reviewer",
            )
        elif cid in targets:
            cases.act(
                c,
                cid,
                Action(
                    action="escalate",
                    reason="A flag matches an injected pattern. Route this fictional case to a second reviewer.",
                ),
                "demo-reviewer",
            )
        else:
            cases.act(
                c,
                cid,
                Action(
                    action="clear",
                    reason="No flagged rule matches an injected pattern in this sample. Close this demonstration case.",
                ),
                "demo-reviewer",
            )
    candidate = versions.create(
        c,
        who,
        Draft(
            base_version=1,
            change_note="Raise the outbound threshold from $2,000 to $2,500 to reduce background flags.",
            changes={"amount_threshold": {"parameters": {"limit_cents": 250000}}},
        ),
    )
    replay.run(c, 1, candidate)
    print(f"Loaded {len(events)} events across {len(accounts)} accounts.")


if __name__ == "__main__":
    with connect() as c:
        seed(c)
