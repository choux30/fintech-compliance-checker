from pydantic import ValidationError

from app.db import jsonb, lock
from app.errors import Problem, require

from . import audit
from .evaluator import Rule, defaults


def load(c, version):
    rows = require(
        c.execute("SELECT * FROM rules WHERE rule_set_id=%s ORDER BY id", (version,)).fetchall(),
        "version",
    )
    return [r["id"] for r in rows], [Rule(**{k: r[k] for k in Rule.model_fields}) for r in rows]


def active(c):
    return require(
        c.execute("SELECT version FROM rule_sets WHERE status='active'").fetchone(),
        "active version",
    )["version"]


def view(c, v):
    row = require(c.execute("SELECT * FROM rule_sets WHERE version=%s", (v,)).fetchone(), "version")
    rules = [r.model_dump() for r in load(c, v)[1]]
    previous = {r.rule_key: r.model_dump() for r in load(c, v - 1)[1]} if v > 1 else {}
    changes = {
        r["rule_key"]: {"before": previous.get(r["rule_key"]), "after": r}
        for r in rules
        if previous.get(r["rule_key"]) != r
    }
    return dict(row, rules=rules, diff=changes)


def create(c, actor, draft=None):
    lock(c)
    v = c.execute("SELECT coalesce(max(version),0)+1 AS v FROM rule_sets").fetchone()["v"]
    if draft:
        rules = load(c, draft.base_version)[1]
        changes = dict(draft.changes)
        for i, r in enumerate(rules):
            patch = changes.pop(r.rule_key, None)
            if patch:
                data = patch.model_dump(exclude_none=True)
                params = r.parameters | data.pop("parameters", {})
                try:
                    rules[i] = Rule(**(r.model_dump() | data | {"parameters": params}))
                except ValidationError as exc:
                    raise Problem(
                        422,
                        "invalid_parameters",
                        f"{r.rule_key}: {exc.errors()[0]['loc']} {exc.errors()[0]['msg']}",
                    ) from exc
        if changes:
            raise Problem(422, "unknown_rule", "Unknown rule key")
    else:
        if v != 1:
            raise Problem(409, "initialized", "Already initialized")
        rules = defaults()
    c.execute(
        """INSERT INTO rule_sets(version,status,created_by,change_note,base_version)
      VALUES(%s,'draft',%s,%s,%s)""",
        (
            v,
            actor,
            draft.change_note if draft else "Initial synthetic screening rules",
            draft.base_version if draft else None,
        ),
    )
    for r in rules:
        c.execute(
            """INSERT INTO rules(rule_set_id,rule_key,template_type,parameters,severity,enabled,explanation_template)
          VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (
                v,
                r.rule_key,
                r.rule_key,
                jsonb(r.parameters),
                r.severity,
                r.enabled,
                r.rule_key + ".check",
            ),
        )
    audit.record(
        c,
        "version",
        v,
        "draft",
        actor,
        {
            "rules": [r.model_dump() for r in rules],
            "note": draft.change_note if draft else "Initial",
        },
    )
    return v


def activate(c, v, actor):
    lock(c)
    row = require(c.execute("SELECT * FROM rule_sets WHERE version=%s", (v,)).fetchone(), "version")
    if row["status"] != "draft":
        raise Problem(409, "not_draft", "Only drafts can be activated")
    old = c.execute(
        "UPDATE rule_sets SET status='retired',retired_at=clock_timestamp() WHERE status='active' RETURNING version"
    ).fetchone()
    if old:
        audit.record(c, "version", old["version"], "retire", actor, {"successor": v})
    c.execute(
        "UPDATE rule_sets SET status='active',activated_at=clock_timestamp() WHERE version=%s", (v,)
    )
    audit.record(c, "version", v, "activate", actor, {"previous": old})
    return {"version": v, "status": "active"}
