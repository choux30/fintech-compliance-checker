"""Manual regeneration only. Review the diff before accepting a new expectation."""

import json
from collections import defaultdict
from pathlib import Path

from app.db import canonical, digest
from app.services.evaluator import VERSION, compile_rules, defaults, evaluate, flags
from app.services.replay import corpus


def golden():
    history = defaultdict(list)
    rules = compile_rules(defaults())
    results = {}
    for event in corpus(None, "fixtures/events.jsonl"):
        rows = evaluate(event, history[event.account_id], rules)
        history[event.account_id].append(event)
        results[event.idempotency_key] = dict(
            flags=flags(rows),
            outcomes="".join(
                {"flag": "F", "pass": "P", "not_applicable": "-"}[r["outcome"]] for r in rows
            ),
            decision=digest(rows),
        )
    return dict(version=VERSION, order=[r.rule_key for r in defaults()], events=results)


if __name__ == "__main__":
    import sys

    path = Path("fixtures/golden_corpus.json")
    result = golden()
    if sys.argv[1:] == ["--write"]:
        path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    elif canonical(json.loads(path.read_text())) != canonical(result):
        raise SystemExit("Golden decisions changed. Review before updating.")
    else:
        print(f"Golden corpus matched: {len(result['events'])} events")
