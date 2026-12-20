import argparse

from app.db import canonical, connect
from app.services.replay import report, run

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=int)
    parser.add_argument("candidate", type=int)
    parser.add_argument("--file", help="Ordered synthetic event JSONL")
    args = parser.parse_args()
    with connect() as c:
        rid = run(c, args.baseline, args.candidate, args.file)
        print(canonical(report(c, rid)))
