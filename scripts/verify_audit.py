from app.db import connect
from app.services.audit import verify

if __name__ == "__main__":
    with connect() as c:
        check = verify(c)
    print(check)
    raise SystemExit(0 if check["valid"] else 1)
