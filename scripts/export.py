"""Export the reviewed seed only. Never embed keys, arbitrary uploads or live notes."""

from pathlib import Path

from app.db import canonical, connect
from app.services import analysis, audit, cases, replay, versions


def snapshot(c):
    c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    check = audit.verify(c)
    if not check["valid"]:
        raise ValueError("Invalid audit chain")
    if (
        c.execute("SELECT count(*) AS n FROM events").fetchone()["n"] != 5000
        or versions.active(c) != 1
    ):
        raise ValueError("Use a clean demo database")
    if c.execute(
        "SELECT 1 FROM audit_log WHERE actor NOT IN ('demo-seed','demo-reviewer') AND entity_type <> 'api_key' LIMIT 1"
    ).fetchone():
        raise ValueError("Build the snapshot before adding manual changes")
    data = {
        "audit": check,
        "stats": analysis.stats(c),
        "sweep": analysis.sweep(c),
        "replay": replay.report(c, 1),
        "versions": [versions.view(c, i) for i in (1, 2)],
        "cases": [cases.detail(c, x["id"]) for x in cases.queue(c, limit=5000)],
    }
    return data


def render(data):
    page = Path("web/template.html").read_text()
    page = page.replace("/*STYLE*/", Path("web/style.css").read_text()).replace(
        "/*APP*/", Path("web/app.js").read_text()
    )
    return page.replace("/*DATA*/", canonical(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    with connect() as c:
        data = snapshot(c)
    Path("docs/index.html").write_text(render(data))
    Path("docs/replay.json").write_text(canonical(data["replay"]) + "\n")
