from . import replay, versions
from .evaluator import compile_rules, evaluate


def rate(n, d):
    return {"n": n, "d": d, "percent": round(100 * n / d, 1) if d else None}


def stats(c):
    rows = c.execute("""SELECT r.rule_key,r.rule_set_id AS version,
       count(*) AS evaluated,count(*) FILTER (WHERE outcome<>'not_applicable') AS applicable,
       count(*) FILTER (WHERE outcome='flag') AS flags,
       count(*) FILTER (WHERE outcome='flag' AND k.status='cleared') AS cleared,
       count(*) FILTER (WHERE outcome='flag' AND l.positives IS NOT NULL) AS labeled_flags,
       count(*) FILTER (WHERE outcome='flag' AND l.positives ? r.rule_key) AS hits
       FROM rules r JOIN rule_outcomes o ON r.id=o.rule_id JOIN evaluations v ON v.id=o.evaluation_id
       JOIN events e ON e.id=v.event_id LEFT JOIN labels l USING(idempotency_key)
       LEFT JOIN case_events ce ON ce.event_id=e.id LEFT JOIN cases k ON k.id=ce.case_id
       GROUP BY r.rule_key,r.rule_set_id ORDER BY version,flags DESC,r.rule_key""").fetchall()
    return [
        dict(
            r,
            flag_rate=rate(r["flags"], r["applicable"]),
            clear_rate=rate(r["cleared"], r["flags"]),
            precision_proxy=rate(r["hits"], r["labeled_flags"]),
        )
        for r in rows
    ]


def sweep(c, version=1):
    events = replay.corpus(c)
    labels = {r["idempotency_key"]: r["positives"] for r in c.execute("SELECT * FROM labels")}
    name = "amount_threshold"
    rule = next(r for r in versions.load(c, version)[1] if r.rule_key == name)
    total = sum(name in names for names in labels.values())
    output = []
    for threshold in (150000, 200000, 225000, 250000, 300000, 350000, 400000):
        tuned = rule.model_copy(update={"parameters": dict(rule.parameters, limit_cents=threshold)})
        compiled = compile_rules([tuned])
        found = [
            e.idempotency_key
            for e in events
            if e.idempotency_key in labels and evaluate(e, [], compiled)[0]["outcome"] == "flag"
        ]
        hits = sum(name in labels[key] for key in found)
        output.append(
            dict(
                limit_cents=threshold,
                flags=len(found),
                precision_proxy=rate(hits, len(found)),
                capture=rate(hits, total),
            )
        )
    return output
