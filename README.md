**Synthetic data only.** This engineering demonstration uses fictional names and lists. It provides no legal or compliance advice and models no real regulation, sanctions list, or reporting obligation.

# Trace | Fintech Compliance Checker with Audit Trail

**[Live demo](https://compliance.kaseymerschoff.com/)** · Replay of saved synthetic results; the full service runs locally.

Six months after a flag, an examiner needs to know what the system saw, which rule applied, and who decided what happened next. Trace keeps the event, the rule snapshot, the observed values and the case history together. It uses Python, FastAPI, PostgreSQL and a static dashboard.

**[Try the public demo](https://trace-fintech-compliance-checker.dyedtarragon512.chatgpt.site/)** · [Download the offline version](docs/index.html)

The dashboard is a read-only snapshot of the synthetic run. No sign-in or API key is required. To use it offline, download the HTML file and open it in a browser. The [recorded replay](docs/replay.json) and [verification notes](docs/verification.md) accompany the demo.

![Trace case queue and two rule explanations for a fictional transfer](docs/cases.png)

## Try one case

Open C-0193. The $3,800 transfer to Demo Veyra Quill triggered an exact fictional list match and exceeded the $2,000 outbound threshold. Expand each reason to inspect its inputs. Select **Audit trail** to see the ingestion, evaluation and case opening. In **Replay**, select a changed event to see a case that would have screened differently under version 2.

## Run locally in three commands

From the extracted project root, with Python 3 and Docker Compose v2 installed, run the following in Terminal.

```sh
python3 scripts/local_env.py
docker compose up --build -d --wait
docker compose run --rm --no-deps init python -m scripts.create_key reader local-review
```

Open [the recorded dashboard](http://127.0.0.1:8000/) or [the live API explorer](http://127.0.0.1:8000/docs). Choose **Authorize** in the explorer and paste the reader key printed by the third command. The dashboard stays fixed to the included run. The API reads the local database. For write access, use the key command with role `writer` or `admin` and a distinct actor. Keep those keys private. See the [developer guide](docs/development.md) for requests, reset guidance and verification.

The first startup migrates and seeds the database. Later starts preserve existing records. Run `docker compose logs init` to inspect the run and `docker compose down` to stop while preserving the volume. Keep the generated .env file with that volume.

## Architecture

```mermaid
flowchart TD
  A["FastAPI and role checks"] --> B["Validate event and check key"]
  B -->|Retry| C["Return stored decision"]
  B -->|New| D["Evaluate eight templates"]
  V["Active rule version"] --> D
  H["Prior account events"] --> D
  D --> E["Store outcomes and attach flags"]
  E --> F["Commit with audit rows"]
  H --> R["Replay two versions"]
  V --> R
  R --> S["Isolated replay tables"]
  S --> T["Read-only snapshot"]
  F --> T
```

Five choices make a decision reproducible.

1. **Rules as data.** Pydantic validates a closed set of templates. PostgreSQL holds the parameters, severity and enabled state of each version.
2. **Deterministic evaluation.** Pure functions take the event, earlier account activity and the compiled version. Time comes from the event. Money uses integer cents.
3. **Version history.** Each evaluation stores its rule set and evaluator version. Activation retires the previous set. Only lifecycle fields can change.
4. **Recorded explanations.** Each result includes observed values and a reason. The rule ID joins to the immutable parameters. Empty and whitespace-only reasons are rejected.
5. **Atomic audit.** A transaction commits the live change and its chained audit entries together. A database failure rolls both back. Historical replays write only to the sandbox schema.

| Design | Benefit | Cost | Decision |
|---|---|---|---|
| Hardcoded rules | Straightforward tests | Every threshold change requires a deploy | Rejected |
| Expression language | Arbitrary conditions | Parsing, isolation, validation and explanation are harder | Deferred |
| Typed templates with JSONB | Change thresholds, lists, windows and severity independently | A new rule shape needs code and tests | Used |

If operators eventually need combinations, a small tree of approved comparisons with depth limits and a reason for every node would be the first experiment. Arbitrary scripts and expression evaluation stay out of the service.

## Rules and examples

| Rule | Main settings | Example from the mechanics |
|---|---|---|
| Amount threshold | Currency, direction, cents | An outbound $2,000.00 meets the $2,000.00 limit. |
| Velocity count | Type, hours, maximum | Four card payments in two hours exceed three. |
| Velocity sum | Type, currency, hours, cents | Two transfers totaling $7,250 exceed $6,500 in 24 hours. |
| Structuring pattern | Type, currency, band, count, hours | Three $1,499.99 deposits fall inside the 12-hour band. |
| Dormant reactivation | Gap in days | A payment follows 30 full days of inactivity. |
| New beneficiary transfer | Days, currency, amount | A $3,150 transfer follows a matching beneficiary addition. |
| Watchlist match | Invented names, normalization | DEMO-ASTER WISP matches Demo Aster Wisp after normalization. |
| Account event sequence | Prior event, hours | A limit increase follows an address change within six hours. |

The [catalog](docs/rule-catalog.md) includes exact example reasons, window boundaries and configuration fields.

## Failure modes

| What can go wrong | Guardrail | Executable test |
|---|---|---|
| A new threshold rewrites an old explanation | Snapshot and evaluator version stored with each decision | test_version_preserves_history |
| An exact threshold is missed | Integer cents, inclusive or exclusive operators by rule | test_amount, test_transfer |
| A retry opens a second case | Unique idempotency key, canonical payload hash and serialized writes | test_concurrent_duplicate, test_batch_atomic |
| A concurrent activation leaves two active versions or none | Transaction lock, partial unique index, deferred active check | test_concurrent_activation, test_no_zero_active |
| A case decision disappears | Locked transitions and append-only actions | test_concurrent_notes, test_case_lifecycle |
| An audit entry is altered or removed | Runtime grants, triggers, sequence, chain and stored tip | test_runtime_privileges, test_detect_tampering, test_tampered_tail |
| The audit insert fails after an event write | Same transaction for both | test_atomic_audit_failure |
| A simulation changes live cases | Sandbox tables, pure evaluator and before/after assertions | test_isolation_and_repeatability |
| A flag lacks a usable explanation | PostgreSQL nonblank check | test_no_reason |
| A code change silently changes results | Golden outcomes and reason digests for every fixture event | test_golden |

## Tuning an outbound threshold

The recorded run contains **5,000 events, 200 accounts and 90 synthetic days**. Version 1 flagged 387 events. Version 2 flagged 240. The only change was the outbound amount limit. Of 272 amount flags in version 1, 125 matched injected amount labels. That gives a precision proxy of 125 / 272, or 46.0%. The other 147 included ordinary generated traffic and deliberate boundary probes.

| Limit | Amount flags / 5,000 events | Label hits / flags | Captured / injected |
|---:|---:|---:|---:|
| $1,500 | 404 | 125 / 404 | 125 / 125 |
| $2,000 | 272 | 125 / 272 | 125 / 125 |
| $2,250 | 175 | 125 / 175 | 125 / 125 |
| **$2,500** | **125** | **125 / 125** | **125 / 125** |
| $3,000 | 100 | 100 / 100 | 100 / 125 |
| $3,500 | 75 | 75 / 75 | 75 / 125 |
| $4,000 | 0 | Undefined (0 / 0) | 0 / 125 |

The draft uses $2,500 because it produces the fewest flags among tested limits that capture every injected amount pattern. At $3,000 it misses 25. The generator caps ordinary payments at $2,450 and injects labeled large amounts starting at $2,750. That separation explains the perfect result at $2,500. It says nothing about real customers.

Every account receives a deliberate scenario. Labels are separate from evaluator inputs. After screening, the seed script uses them to simulate selected case decisions. Clear rates reflect that script. For example, 30 of 272 amount flags were in cleared cases. A case can hold several flags. Cases left open or in review remain in the denominator. The per-rule dashboard divides flags by applicable events, and excludes unlabeled API submissions from the precision proxy.

## What carried over from the ledger

The ledger and checker share the patterns of integer amounts, idempotency and transactional audit records. The checker adds account history, versioned policy, case review and counterfactual replay. Its audit and ingestion code are implemented here. The examiner's question is what someone could reconstruct later from the stored record.

## Verification and limits

The local suite passed **138 tests** on PostgreSQL 16. The golden fixture covers 40,000 rule outcomes. The included GitHub Actions workflow runs lint, tests, golden verification, seeding, export and browser checks. The public demo serves the recorded dashboard. See the Actions tab for the current CI status.

This is a single-database teaching project. It serializes live writes and loads account history into memory. It does not move money, identify real people, issue filings or screen against real lists. Any resemblance to actual names is coincidental. Silent edits and opaque machine-learning scores would undermine reconstruction. A later study could explore ranking synthetic cases for review while leaving the recorded rules and outcomes intact.
