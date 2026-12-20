from app.db import connect
from app.services import analysis, audit, replay
from scripts.seed import seed

if __name__ == "__main__":
    with connect() as c:
        seed(c)
    with connect() as c:
        print(replay.report(c, 1)["summary"])
        print(
            "Rule                            Flags / applicable    Cleared / flags     Label hits / labeled flags"
        )
        for r in analysis.stats(c):
            print(
                f"{r['rule_key']:32}",
                *[
                    f"{r[k]['n']} / {r[k]['d']}".ljust(20)
                    for k in ("flag_rate", "clear_rate", "precision_proxy")
                ],
            )
        print(analysis.sweep(c))
        check = audit.verify(c)
        print(check)
        if not check["valid"]:
            raise SystemExit(1)
