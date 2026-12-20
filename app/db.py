import json
import os
from datetime import UTC, datetime
from hashlib import sha256

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def connect(url=None):
    return psycopg.connect(
        url or os.environ["DATABASE_URL"], row_factory=dict_row, options="-c timezone=UTC"
    )


def lock(c):
    # Acquire before reading any mutable state. Released on commit or rollback.
    c.execute("SELECT pg_advisory_xact_lock(722601)")


def canonical(value):
    def encode(x):
        if isinstance(x, datetime):
            return x.astimezone(UTC).isoformat()
        raise TypeError(type(x))

    return json.dumps(value, default=encode, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


jsonb = Jsonb
