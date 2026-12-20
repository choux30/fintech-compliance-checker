# Verification record

Local run on December 20, 2026 with Python 3.12 and PostgreSQL 16.2. All accounts, events and reviewer actions are synthetic.

| Check | Observed result |
|---|---|
| Fresh virtual environment | Installed project and test dependencies. pip check found no broken requirements. |
| Fresh database | Alembic migration, runtime grants and seed completed. |
| Test suite | 138 passed. The installed Starlette test client warns that its httpx integration is deprecated. |
| Golden comparison | Matched 5,000 events and 40,000 individual outcomes including reason digests. |
| Seed audit | Verified all 10,692 rows before issuing any keys. |
| API over HTTP | Uvicorn with the limited runtime login served health, HTML, events, cases, analysis, versions, replay and audit. Writer activation was rejected. Admin activation succeeded. An exact retry preserved the original flag. A new $2,200 withdrawal passed v2. |
| Replay | 387 flagged events in v1 and 240 in v2. All 147 changed events were linked to their original cases. Two full fixture replays produced equal summaries and changes. |
| Dashboard | Chromium at 1380 × 960 and 390 × 844. All four views passed the automated axe WCAG 2.0 and 2.1 A/AA checks. Additional checks covered search, switching events, expanding results, history, audit details and replay navigation. |
| Release | Docker Compose and hosted GitHub Actions were not executed. The [public dashboard](https://trace-fintech-compliance-checker.dyedtarragon512.chatgpt.site/) served the recorded application and synthetic data without authentication. No API credentials are published. See the Actions tab for subsequent hosted runs. |

## Trace a decision

In the bundled dashboard, open C-0193 and inspect event 4981. Its original USD amount is 380000 cents. The amount condition compares it to 200000. The counterparty matches the first invented list entry exactly. The audit excerpt includes the canonical input hash, decision digest and case link. Its sequence numbers refer to the full log. The HTML records a verification result at export. Use GET /audit/verify to recheck a running database.

The log uses SHA-256 over canonical JSON containing the previous digest, sequence, UTC timestamp, actor, action, entity and details. A separate tip records the last sequence and hash. Application writes take a transaction-scoped advisory lock before reading mutable state. This keeps concurrent decisions and audit sequence allocation ordered. It limits throughput. A privileged administrator able to rewrite the entire chain and its tip is outside this threat model. The checker does not independently attest an external backup.

## Reproducibility

The generator uses seed 724. Run `python -m generator.generate` to regenerate the accounts, event stream and labels. The byte comparison test protects all three. The evaluator never reads the label file. The golden file contains rule order, outcome codes, flag names and a digest of the full eight-rule result per key. F means flag, P means pass and a hyphen means not applicable.

Run `python -m scripts.golden` for a comparison. If a deliberate change needs a new baseline, inspect affected events, update the evaluator version, run `python -m scripts.golden --write` and review the fixture diff. Keep older code revisions available for exact historical reconstruction. Rule versions alone cannot recover code that has been replaced.

Run metadata, receipt times and the audit hash chain vary between fresh seeds. Ordered input bytes, evaluated outcomes, reason text and replay summary are reproducible. The replay compares stored templates using the installed evaluator version.

## Evidence

- [Recorded run and event-level changes](replay.json)
- [Case queue](cases.png)
- [Mobile case view](mobile.png)
- [Threshold sweep](analysis.png)

Automated accessibility checks do not cover every assistive technology or device. The mobile check used a simulated viewport.
