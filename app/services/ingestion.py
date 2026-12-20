from collections import defaultdict

from app.db import digest, jsonb, lock
from app.errors import Problem, require
from app.schemas import Event

from . import audit, cases, versions
from .evaluator import VERSION, compile_rules, evaluate, flags


def get(c, eid):
    row = require(
        c.execute(
            """SELECT e.*,v.id AS evaluation_id,v.rule_set_id,v.evaluator_version,v.evaluated_at,
    v.overall_outcome,a.case_id FROM events e JOIN evaluations v ON v.event_id=e.id
    LEFT JOIN case_events a ON a.event_id=e.id WHERE e.id=%s""",
            (eid,),
        ).fetchone(),
        "event",
    )
    row["rules"] = c.execute(
        """SELECT o.rule_id,r.rule_key,r.severity,r.parameters,o.outcome,o.observed_values,o.reason_text
        FROM rule_outcomes o JOIN rules r ON r.id=o.rule_id WHERE evaluation_id=%s ORDER BY r.id""",
        (row["evaluation_id"],),
    ).fetchall()
    return row


def ingest(c, events, actor):
    lock(c)
    v = versions.active(c)
    ids, rules = versions.load(c, v)
    compiled = compile_rules(rules)
    accounts = list({e.account_id for e in events})
    if len(c.execute("SELECT id FROM accounts WHERE id=ANY(%s)", (accounts,)).fetchall()) != len(
        accounts
    ):
        raise Problem(422, "unknown_account", "account_id must refer to a seeded account")
    history = defaultdict(list)
    for row in c.execute(
        "SELECT raw_payload FROM events WHERE account_id=ANY(%s) ORDER BY id", (accounts,)
    ):
        old = Event(**row["raw_payload"])
        history[old.account_id].append(old)
    responses = []
    for e in events:
        data = e.model_dump(mode="json", exclude_none=True)
        fingerprint = digest(data)
        existing = c.execute(
            "SELECT id,payload_hash FROM events WHERE idempotency_key=%s", (e.idempotency_key,)
        ).fetchone()
        if existing:
            if existing["payload_hash"] != fingerprint:
                raise Problem(409, "key_conflict", "Key already used with a different payload")
            stored = get(c, existing["id"])
            responses.append(
                dict(
                    event_id=existing["id"],
                    case_id=stored["case_id"],
                    version=stored["rule_set_id"],
                    outcome=stored["overall_outcome"],
                    flags=flags(stored["rules"]),
                )
            )
            continue
        eid = c.execute(
            """INSERT INTO events(idempotency_key,account_id,event_type,direction,amount_cents,currency,
          counterparty_name,counterparty_account_ref,occurred_at,raw_payload,payload_hash)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (
                e.idempotency_key,
                e.account_id,
                e.event_type,
                e.direction,
                e.amount_cents,
                e.currency,
                e.counterparty_name,
                e.counterparty_account_ref,
                e.occurred_at,
                jsonb(data),
                fingerprint,
            ),
        ).fetchone()["id"]
        audit.record(
            c, "event", eid, "ingest", actor, dict(payload_hash=fingerprint, key=e.idempotency_key)
        )
        rows = evaluate(e, history[e.account_id], compiled)
        history[e.account_id].append(e)
        hits = [r for r in rows if r["outcome"] == "flag"]
        outcome = "flag" if hits else "pass"
        evaluation = c.execute(
            """INSERT INTO evaluations(event_id,rule_set_id,overall_outcome,evaluator_version)
          VALUES(%s,%s,%s,%s) RETURNING id""",
            (eid, v, outcome, VERSION),
        ).fetchone()["id"]
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO rule_outcomes VALUES(%s,%s,%s,%s,%s,%s)",
                [
                    (
                        evaluation,
                        rid,
                        v,
                        r["outcome"],
                        jsonb(r["observed_values"]),
                        r["reason_text"],
                    )
                    for rid, r in zip(ids, rows, strict=True)
                ],
            )
        audit.record(
            c,
            "evaluation",
            evaluation,
            "evaluate",
            actor,
            dict(
                event_id=eid, version=v, code=VERSION, flags=flags(rows), decision_hash=digest(rows)
            ),
        )
        cid = cases.attach(c, e.account_id, eid, evaluation, hits, actor) if hits else None
        responses.append(
            dict(event_id=eid, case_id=cid, version=v, outcome=outcome, flags=flags(rows))
        )
    return responses
