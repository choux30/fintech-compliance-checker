from app.services import analysis, replay
from app.services.evaluator import compile_rules, defaults, evaluate


def test_determinism(event):
    rules = compile_rules(defaults())
    result = evaluate(event, [], rules)
    assert all(evaluate(event, [], rules) == result for _ in range(100))


def test_isolation_and_repeatability(db):
    def counts():
        return [
            db.execute("SELECT count(*) AS n FROM " + t).fetchone()["n"]
            for t in ("cases", "case_events", "evaluations", "audit_log", "rule_outcomes", "events")
        ]

    start = counts()
    first = replay.report(db, replay.run(db, 1, 2, "fixtures/events.jsonl"))
    again = replay.report(db, replay.run(db, 1, 2, "fixtures/events.jsonl"))
    assert first["summary"] == again["summary"] == replay.report(db, 1)["summary"]
    assert first["changes"] == again["changes"]
    assert counts() == start
    assert len(first["changes"]) == 147


def test_analysis(db):
    r = next(
        x for x in analysis.stats(db) if x["version"] == 1 and x["rule_key"] == "amount_threshold"
    )
    assert r["precision_proxy"] == dict(n=125, d=272, percent=46.0)
    assert r["clear_rate"]["n"] >= 30


def test_sweep(db):
    rows = analysis.sweep(db)
    assert [x["flags"] for x in rows] == [404, 272, 175, 125, 100, 75, 0]
    assert rows[-1]["precision_proxy"]["percent"] is None
