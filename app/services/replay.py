from collections import Counter, defaultdict
from pathlib import Path

from app.db import digest, jsonb
from app.errors import require
from app.schemas import Event

from . import versions
from .evaluator import VERSION, compile_rules, evaluate, flags


def corpus(c, path=None):
    if path:
        return [
            Event.model_validate_json(line)
            for line in Path(path).read_text().splitlines()
            if line.strip()
        ]
    return [
        Event(**x["raw_payload"]) for x in c.execute("SELECT raw_payload FROM events ORDER BY id")
    ]


def compare(events, before, after):
    compiled = [compile_rules(rules) for rules in (before, after)]
    counts = [Counter(), Counter()]
    history = defaultdict(list)
    details = []
    totals = [0, 0]
    for e in events:
        outcomes = []
        for i, rules in enumerate(compiled):
            found = flags(evaluate(e, history[e.account_id], rules))
            counts[i].update(found)
            totals[i] += bool(found)
            outcomes.append(found)
        history[e.account_id].append(e)
        a, b = outcomes

        def state(x):
            return "flag" if x else "pass"

        changes = ["removed " + r for r in a if r not in b] + [
            "added " + r for r in b if r not in a
        ]
        details.append(
            dict(
                event_id=e.idempotency_key,
                baseline_outcome=state(a),
                candidate_outcome=state(b),
                flipped=bool(a) != bool(b),
                flip_reason=", ".join(changes),
            )
        )
    deltas = {
        r.rule_key: dict(
            baseline=counts[0][r.rule_key],
            candidate=counts[1][r.rule_key],
            delta=counts[1][r.rule_key] - counts[0][r.rule_key],
        )
        for r in before
    }
    return dict(
        events=len(events),
        baseline_flags=totals[0],
        candidate_flags=totals[1],
        baseline_passes=len(events) - totals[0],
        candidate_passes=len(events) - totals[1],
        flips=sum(x["flipped"] for x in details),
        per_rule=deltas,
        evaluator_version=VERSION,
        corpus_hash=digest([e.model_dump(mode="json", exclude_none=True) for e in events]),
    ), details


def run(c, baseline, candidate, path=None):
    first, second = [versions.load(c, v)[1] for v in (baseline, candidate)]
    rid = c.execute(
        """INSERT INTO sandbox.replay_runs(corpus,baseline,candidate) VALUES(%s,%s,%s) RETURNING id""",
        (Path(path).name if path else "stored events", baseline, candidate),
    ).fetchone()["id"]
    summary, details = compare(corpus(c, path), first, second)
    with c.cursor() as cur:
        cur.executemany(
            "INSERT INTO sandbox.replay_outcomes VALUES (%s,%s,%s,%s,%s,%s)",
            [(rid, *item.values()) for item in details],
        )
    c.execute(
        "UPDATE sandbox.replay_runs SET finished_at=clock_timestamp(),summary=%s WHERE id=%s",
        (jsonb(summary), rid),
    )
    return rid


def report(c, rid):
    row = require(
        c.execute("SELECT * FROM sandbox.replay_runs WHERE id=%s", (rid,)).fetchone(), "replay"
    )
    row["changes"] = c.execute(
        """SELECT event_id,baseline_outcome,candidate_outcome,flipped,flip_reason
      FROM sandbox.replay_outcomes WHERE replay_run_id=%s AND flip_reason<>'' ORDER BY event_id""",
        (rid,),
    ).fetchall()
    return row
