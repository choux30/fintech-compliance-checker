from concurrent.futures import ThreadPoolExecutor

import pytest

from app.db import connect
from app.schemas import Action, Draft
from app.services import audit, cases, ingestion, versions


def test_public(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/cases").status_code == 401


@pytest.mark.parametrize(
    "url",
    [
        "/cases",
        "/cases/1",
        "/events/1",
        "/rule-sets",
        "/rule-sets/2",
        "/replays/1",
        "/analysis/rules",
        "/audit/verify",
    ],
)
def test_reader(client, cluster, url):
    assert client.get(url, headers=cluster["reader"]).status_code == 200


def test_pagination(client, cluster):
    def page(cursor):
        return client.get(
            f"/cases?limit=5&after={cursor}&severity=high", headers=cluster["reader"]
        ).json()

    p = page(0)
    assert len(p) == 5 and all(i["severity"] == "high" for i in p)
    assert p == page(0) and p[-1]["id"] < page(p[-1]["id"])[0]["id"]


def test_no_write(client, cluster, event):
    assert (
        client.post(
            "/events", json=event.model_dump(mode="json"), headers=cluster["reader"]
        ).status_code
        == 403
    )
    assert client.post("/rule-sets/2/activate", headers=cluster["writer"]).status_code == 403


def test_read_only(client, cluster, monkeypatch):
    monkeypatch.setenv("READ_ONLY", "1")
    assert client.post("/rule-sets/2/activate", headers=cluster["admin"]).status_code == 403


@pytest.mark.parametrize("action", ["clear", "escalate", "note", "assign"])
def test_blank_action(client, cluster, action):
    response = client.post(
        "/cases/1/actions", json={"action": action, "reason": "   "}, headers=cluster["writer"]
    )
    assert response.status_code == 422
    assert response.json()["error"]["fields"]


def test_404(client, cluster):
    r = client.get("/cases/9000000", headers=cluster["reader"])
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_batch_atomic(client, cluster, event):
    payload = event.model_dump(mode="json")
    r = client.post(
        "/events/batch", json=[payload, dict(payload, amount_cents=1)], headers=cluster["writer"]
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "key_conflict"
    with connect() as c:
        assert not c.execute(
            "SELECT id FROM events WHERE idempotency_key=%s", (event.idempotency_key,)
        ).fetchone()


def test_bad_rule(client, cluster):
    r = client.post(
        "/rule-sets",
        headers=cluster["admin"],
        json={
            "base_version": 1,
            "change_note": "Bad limit",
            "changes": {"amount_threshold": {"parameters": {"limit_cents": -1}}},
        },
    )
    assert r.status_code == 422 and "limit_cents" in r.text


def test_admin(client, cluster):
    r = client.post(
        "/rule-sets",
        headers=cluster["admin"],
        json={
            "base_version": 1,
            "change_note": "Change severity",
            "changes": {"velocity_count": {"severity": "medium"}},
        },
    )
    assert r.status_code == 200
    v = r.json()["version"]
    assert client.post(f"/rule-sets/{v}/activate", headers=cluster["admin"]).status_code == 200


def test_concurrent_activation(cluster):
    with connect() as c:
        versions_to_activate = [
            versions.create(
                c,
                "test",
                Draft(
                    base_version=1,
                    change_note="Copy",
                    changes={"velocity_count": {"enabled": True}},
                ),
            )
            for _ in range(2)
        ]

    def activate(v):
        with connect() as c:
            return versions.activate(c, v, "test")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(activate, versions_to_activate))
    with connect() as c:
        rows = c.execute("SELECT version FROM rule_sets WHERE status='active'").fetchall()
        assert len(rows) == 1 and rows[0]["version"] in versions_to_activate


def test_concurrent_duplicate(cluster, event):
    def submit(_):
        with connect() as c:
            c.execute("SET LOCAL ROLE checker_runtime")
            return ingestion.ingest(c, [event], "desk")

    with ThreadPoolExecutor(3) as pool:
        a, b, d = pool.map(submit, range(3))
    assert a == b == d


def test_concurrent_notes(cluster):
    def note(i):
        with connect() as c:
            cases.act(c, 1, Action(action="note", reason=f"Checked {i}"), "test")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(note, range(4)))
    with connect() as c:
        assert len(cases.detail(c, 1)["actions"]) == 4
        assert audit.verify(c)["valid"]


def test_valid_api_ingestion_and_case(client, cluster, event):
    body = event.model_dump(mode="json")
    body["account_id"] = "SYN-0200"
    w = cluster["writer"]
    first = client.post("/events", json=body, headers=w)
    assert first.status_code == 200
    assert first.content == client.post("/events", json=body, headers=w).content
    row = first.json()
    assert row["outcome"] == "flag"
    detail = client.get(f"/events/{row['event_id']}", headers=w).json()
    assert len(detail["rules"]) == 8 and detail["payload_hash"]
    result = client.post(
        f"/cases/{row['case_id']}/actions",
        json={"action": "note", "reason": "API test note"},
        headers=w,
    )
    assert result.status_code == 200


def test_setup_and_validation(client, cluster, event):
    assert client.get("/openapi.json").status_code == 200
    for value in [0, -1, 1.5, True, "100"]:
        invalid = event.model_dump(mode="json") | {"amount_cents": value}
        r = client.post("/events", json=invalid, headers=cluster["writer"])
        assert (
            r.status_code == 422 and r.json()["error"]["fields"][0]["field"] == "body.amount_cents"
        )


def test_api_replay(client, cluster):
    r = client.post("/replays", json={"baseline": 1, "candidate": 2}, headers=cluster["writer"])
    assert r.status_code == 200
    report = client.get("/replays/" + str(r.json()["id"]), headers=cluster["reader"]).json()
    assert report["summary"]["flips"] == 147
