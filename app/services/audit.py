from datetime import UTC, datetime

from app.db import digest, jsonb, lock


def record(c, entity, identifier, action, actor, details):
    lock(c)
    tip = c.execute("SELECT * FROM audit_tip").fetchone()
    row = dict(
        sequence=tip["n"] + 1,
        prev_hash=tip["digest"],
        entity_type=entity,
        entity_id=str(identifier),
        action=action,
        actor=actor,
        details=details,
        created_at=datetime.now(UTC),
    )
    hashed = digest(row)
    c.execute(
        """INSERT INTO audit_log VALUES (%(sequence)s,%(prev_hash)s,%(row_hash)s,
      %(entity_type)s,%(entity_id)s,%(action)s,%(actor)s,%(details)s,%(created_at)s)""",
        dict(row, details=jsonb(details), row_hash=hashed),
    )


def verify(c):
    tip = c.execute("SELECT * FROM audit_tip").fetchone()
    previous = "0" * 64
    n = 0
    with c.cursor(name="audit_scan") as cur:
        cur.execute("SELECT * FROM audit_log WHERE sequence<=%s ORDER BY sequence", (tip["n"],))
        for row in cur:
            n += 1
            stored = row.pop("row_hash")
            if row["sequence"] != n or row["prev_hash"] != previous or digest(row) != stored:
                return dict(valid=False, first_invalid=n)
            previous = stored
    if n != tip["n"] or previous != tip["digest"]:
        return dict(valid=False, first_invalid=n + 1)
    return dict(valid=True, rows=n, head=previous)
