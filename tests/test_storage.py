import psycopg
import pytest

from app.db import connect
from app.errors import Problem
from app.schemas import Action, Draft
from app.services import audit, cases, ingestion, versions


def test_duplicate_and_conflict(db, event):
    first = ingestion.ingest(db, [event], "desk")[0]
    assert first == ingestion.ingest(db, [event], "desk")[0]
    with pytest.raises(Problem, match="different payload"):
        ingestion.ingest(db, [event.model_copy(update={"amount_cents": 1})], "desk")


def test_version_preserves_history(db, event):
    first = ingestion.ingest(db, [event], "desk")[0]
    original = ingestion.get(db, first["event_id"])
    version = versions.create(
        db,
        "desk",
        Draft(
            base_version=1,
            change_note="Raise cap",
            changes={"amount_threshold": {"parameters": {"limit_cents": 550000}}},
        ),
    )
    versions.activate(db, version, "desk")
    assert versions.active(db) == version
    assert ingestion.get(db, first["event_id"]) == original
    assert ingestion.ingest(db, [event], "desk")[0] == first
    assert (
        versions.view(db, version)["diff"]["amount_threshold"]["after"]["parameters"]["limit_cents"]
        == 550000
    )
    assert [
        r["action"]
        for r in db.execute("SELECT action FROM audit_log ORDER BY sequence DESC LIMIT 3")
    ] == ["activate", "retire", "draft"]


def test_version_diff(db):
    change = versions.view(db, 2)["diff"]
    assert list(change) == ["amount_threshold"]
    assert change["amount_threshold"]["before"]["parameters"]["limit_cents"] == 200000


def test_unique_active(db):
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute("UPDATE rule_sets SET status='active',activated_at=now() WHERE version=2")


def test_no_zero_active(db):
    db.execute("UPDATE rule_sets SET status='retired',retired_at=now() WHERE status='active'")
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("SET CONSTRAINTS ALL IMMEDIATE")


def test_case_lifecycle(db, event):
    first = ingestion.ingest(db, [event], "desk")[0]
    cid = first["case_id"]
    second = event.model_copy(update={"idempotency_key": event.idempotency_key + "x"})
    assert ingestion.ingest(db, [second], "desk")[0]["case_id"] == cid
    for action in [
        Action(action="assign", assignee="Desk-B"),
        Action(action="note", reason="Sample checked"),
        Action(action="escalate", reason="Second review"),
    ]:
        cases.act(db, cid, action, "reviewer")
    detail = cases.detail(db, cid)
    assert len(detail["events"]) >= 2 and detail["status"] == "escalated"
    assert [r["action"] for r in detail["actions"][-3:]] == ["assign", "note", "escalate"]
    assert [r["action"] for r in detail["audit"][-3:]] == ["assign", "note", "escalate"]
    with pytest.raises(Problem, match="closed"):
        cases.act(db, cid, Action(action="clear", reason="Late"), "desk")
    assert (
        ingestion.ingest(
            db, [event.model_copy(update={"idempotency_key": event.idempotency_key + "y"})], "desk"
        )[0]["case_id"]
        != cid
    )


@pytest.mark.parametrize(
    "query",
    [
        "UPDATE audit_log SET actor='oops'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
        "UPDATE events SET direction='in'",
        "UPDATE rules SET enabled=false",
        "DELETE FROM case_actions",
    ],
)
def test_runtime_privileges(db, query):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute(query)


@pytest.mark.parametrize(
    "table", ["audit_log", "events", "rules", "case_actions", "evaluations", "rule_outcomes"]
)
def test_trigger(cluster, table):
    with pytest.raises(psycopg.errors.RaiseException, match="Append-only"), connect() as c:
        c.execute("DELETE FROM " + table)


def test_no_reason(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("""INSERT INTO rule_outcomes SELECT evaluation_id,rule_id,rule_set_id,'flag',observed_values,'  '
                    FROM rule_outcomes LIMIT 1""")


def test_close_reason(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("UPDATE cases SET status='cleared',closed_at=now(),close_reason='  ' WHERE id=1")


def test_detect_tampering(cluster):
    with connect() as c:
        assert audit.verify(c)["valid"]
        c.execute("ALTER TABLE audit_log DISABLE TRIGGER immutable")
        c.execute("UPDATE audit_log SET actor='changed' WHERE sequence=32")
        assert audit.verify(c) == dict(valid=False, first_invalid=32)
        c.rollback()


def test_atomic_audit_failure(cluster, monkeypatch, event):
    def fail(*args, **kwargs):
        raise RuntimeError("Audit unavailable")

    monkeypatch.setattr(audit, "record", fail)
    with pytest.raises(RuntimeError), connect() as c:
        ingestion.ingest(c, [event], "desk")
    with connect() as c:
        assert not c.execute(
            "SELECT 1 FROM events WHERE idempotency_key=%s", (event.idempotency_key,)
        ).fetchone()


def test_missing_snapshot_rules(db):
    db.execute(
        "INSERT INTO rule_sets(version,status,created_by,change_note) VALUES (510,'draft','test','Empty')"
    )
    with pytest.raises(psycopg.errors.RaiseException, match="Incomplete rule snapshot"):
        db.execute("SET CONSTRAINTS ALL IMMEDIATE")


def test_tampered_tail(cluster):
    with connect() as c:
        c.execute("ALTER TABLE audit_log DISABLE TRIGGER immutable")
        last = c.execute(
            "DELETE FROM audit_log WHERE sequence=(SELECT n FROM audit_tip) RETURNING sequence"
        ).fetchone()
        assert audit.verify(c) == dict(valid=False, first_invalid=last["sequence"])
        c.rollback()
