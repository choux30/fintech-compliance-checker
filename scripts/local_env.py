"""Generate local database passwords once. Standard library only."""

import os
import secrets
from pathlib import Path

if __name__ == "__main__":
    if Path(".env").exists():
        print("Existing .env preserved.")
    else:
        with os.fdopen(os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            for name in ("OWNER_PASSWORD", "RUNTIME_PASSWORD"):
                f.write(f"{name}={secrets.token_hex(24)}\n")
        print("Created .env with local database credentials.")
