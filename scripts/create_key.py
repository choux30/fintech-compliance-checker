import argparse
import os
import secrets
from hashlib import sha256

from app.db import connect, lock
from app.services.audit import record


def create(c, role, actor, key=None):
    lock(c)
    key = key or secrets.token_urlsafe(32)
    fingerprint = sha256(key.encode()).hexdigest()
    c.execute(
        "INSERT INTO api_keys(key_hash,role,actor) VALUES (%s,%s,%s)", (fingerprint, role, actor)
    )
    record(c, "api_key", fingerprint[:12], "issue", "operator", dict(role=role, actor=actor))
    return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["reader", "writer", "admin"])
    parser.add_argument("actor")
    args = parser.parse_args()
    with connect(os.getenv("ADMIN_DATABASE_URL")) as c:
        key = create(c, args.role, args.actor)
    print(key)
