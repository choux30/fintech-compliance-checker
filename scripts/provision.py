"""Run once per dedicated database as owner, after migration."""

import os

from psycopg import sql

from app.db import connect


def provision(c, password):
    if not c.execute("SELECT 1 FROM pg_roles WHERE rolname='checker_runtime'").fetchone():
        c.execute(
            sql.SQL("CREATE ROLE checker_runtime LOGIN PASSWORD {}").format(sql.Literal(password))
        )
    c.execute("""
    GRANT USAGE ON SCHEMA public,sandbox TO checker_runtime;
    GRANT SELECT ON ALL TABLES IN SCHEMA public,sandbox TO checker_runtime;
    GRANT INSERT ON events,evaluations,rule_outcomes,cases,case_events,case_actions,
        audit_log,rule_sets,rules,sandbox.replay_runs,sandbox.replay_outcomes TO checker_runtime;
    GRANT UPDATE(status,activated_at,retired_at) ON rule_sets TO checker_runtime;
    GRANT UPDATE(status,severity,closed_at,close_reason,assigned_to) ON cases TO checker_runtime;
    GRANT UPDATE(finished_at,summary) ON sandbox.replay_runs TO checker_runtime;
    GRANT USAGE ON ALL SEQUENCES IN SCHEMA public,sandbox TO checker_runtime;
    """)


if __name__ == "__main__":
    with connect(os.environ["ADMIN_DATABASE_URL"]) as c:
        provision(c, os.environ["RUNTIME_PASSWORD"])
