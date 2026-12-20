import os
from hashlib import sha256

from fastapi import Depends, Security
from fastapi.security import APIKeyHeader

from app.db import connect
from app.errors import Problem

header = APIKeyHeader(name="X-API-Key", auto_error=False)
roles = ["reader", "writer", "admin"]


def database():
    with connect() as c:
        yield c


def access(required):
    def check(key=Security(header), c=Depends(database, scope="function")):
        if required != "reader" and os.getenv("READ_ONLY", "0") == "1":
            raise Problem(403, "read_only", "Writes disabled in this deployment")
        user = (
            c.execute(
                "SELECT role,actor FROM api_keys WHERE key_hash=%s AND revoked_at IS NULL",
                (sha256((key or "").encode()).hexdigest(),),
            ).fetchone()
            if key
            else None
        )
        if not user:
            raise Problem(401, "invalid_key", "Supply a valid X-API-Key")
        if roles.index(user["role"]) < roles.index(required):
            raise Problem(403, "forbidden", "Insufficient role")
        return c, user["actor"]

    return Depends(check)


reader, writer, admin = map(access, roles)
