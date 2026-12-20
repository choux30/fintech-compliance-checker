from app.db import lock
from app.errors import Problem, require

from . import audit
from .evaluator import LEVELS


def attach(c, account, event, evaluation, flags, actor):
    current = c.execute(
        "SELECT * FROM cases WHERE account_id=%s AND closed_at IS NULL FOR UPDATE", (account,)
    ).fetchone()
    levels = [x["severity"] for x in flags]
    if current:
        levels.append(current["severity"])
    maximum = max(levels, key=LEVELS.index)
    if current:
        cid = current["id"]
        c.execute("UPDATE cases SET severity=%s WHERE id=%s", (maximum, cid))
    else:
        cid = c.execute(
            "INSERT INTO cases(account_id,status,severity) VALUES(%s,'open',%s) RETURNING id",
            (account, maximum),
        ).fetchone()["id"]
    c.execute(
        "INSERT INTO case_events(case_id,event_id,evaluation_id) VALUES(%s,%s,%s)",
        (cid, event, evaluation),
    )
    audit.record(
        c,
        "case",
        cid,
        "attach" if current else "open",
        actor,
        dict(event_id=event, evaluation_id=evaluation, severity=maximum),
    )
    return cid


def act(c, cid, action, actor):
    lock(c)
    case = require(
        c.execute("SELECT * FROM cases WHERE id=%s FOR UPDATE", (cid,)).fetchone(), "case"
    )
    if case["closed_at"]:
        raise Problem(409, "closed_case", "Case is closed")
    verb = action.action
    reason = action.reason or f"Assigned to {action.assignee}"
    if verb == "assign":
        c.execute(
            "UPDATE cases SET assigned_to=%s,status='in_review' WHERE id=%s", (action.assignee, cid)
        )
    elif verb in ("clear", "escalate"):
        c.execute(
            "UPDATE cases SET status=%s,closed_at=clock_timestamp(),close_reason=%s WHERE id=%s",
            ("cleared" if verb == "clear" else "escalated", reason, cid),
        )
    c.execute(
        "INSERT INTO case_actions(case_id,action,actor,reason_text,assignee) VALUES (%s,%s,%s,%s,%s)",
        (cid, verb, actor, reason, action.assignee),
    )
    audit.record(c, "case", cid, verb, actor, {"reason": reason, "assignee": action.assignee})
    return c.execute("SELECT * FROM cases WHERE id=%s", (cid,)).fetchone()


def queue(c, status=None, severity=None, after=0, limit=50):
    return c.execute(
        """SELECT * FROM cases WHERE id>%s AND status=coalesce(%s,status)
                     AND severity=coalesce(%s,severity) ORDER BY id LIMIT %s""",
        (after, status, severity, limit),
    ).fetchall()


def detail(c, cid):
    from .ingestion import get

    case = require(c.execute("SELECT * FROM cases WHERE id=%s", (cid,)).fetchone(), "case")
    ids = c.execute(
        "SELECT event_id,evaluation_id FROM case_events WHERE case_id=%s ORDER BY event_id", (cid,)
    ).fetchall()
    events = [get(c, i["event_id"]) for i in ids]
    actions = c.execute(
        "SELECT * FROM case_actions WHERE case_id=%s ORDER BY id", (cid,)
    ).fetchall()
    logs = c.execute(
        """SELECT * FROM audit_log WHERE (entity_type='case' AND entity_id=%s)
       OR (entity_type='event' AND entity_id=ANY(%s)) OR (entity_type='evaluation' AND entity_id=ANY(%s))
       ORDER BY sequence""",
        (str(cid), [str(i["event_id"]) for i in ids], [str(i["evaluation_id"]) for i in ids]),
    ).fetchall()
    return dict(case, events=events, actions=actions, audit=logs)
