# Developer guide

Use only invented event data, operator names and notes. The API constrains identifiers, account references and counterparty names. Free-text reasons and notes still require care. Never enter personal information.

## Local API

Start at the repository root using the README. The one-shot init container has owner access for migration, provisioning, seeding and key issuance. The web process uses checker_runtime. The database stays on the Compose network. The API binds to the local loopback address.

Create writer and admin credentials for local exercises. These commands capture the printed keys in shell variables.

```sh
WRITER=$(docker compose run --rm --no-deps -T init python -m scripts.create_key writer demo-writer)
ADMIN=$(docker compose run --rm --no-deps -T init python -m scripts.create_key admin demo-admin)
BASE=http://127.0.0.1:8000
```

Submit the same request twice. The response stays the same. Changing the amount while keeping the key gives HTTP 409.

```sh
curl -sS "$BASE/events" -H "X-API-Key: $WRITER" -H 'Content-Type: application/json' \
  -d '{"idempotency_key":"SYN-example-01","account_id":"SYN-0200","event_type":"withdrawal","occurred_at":"2026-04-01T00:00:00Z","direction":"out","amount_cents":220000,"currency":"USD"}'
curl -sS "$BASE/cases?status=open&severity=high&limit=10" -H "X-API-Key: $WRITER"
curl -sS "$BASE/cases/193" -H "X-API-Key: $WRITER"
curl -sS "$BASE/cases/193/actions" -H "X-API-Key: $WRITER" -H 'Content-Type: application/json' \
  -d '{"action":"assign","assignee":"Desk-B"}'
```

Valid case actions are assign, note, clear and escalate. Use the reason field for all actions except assignment. Clear and escalate close the case. A subsequent flagged event opens a new case. The queue uses an ascending ID cursor. Supply the last ID as after for the next page.

Create a draft, compare versions and run a replay. The following example assumes the first new draft is version 3. Use the returned version when working in a modified database.

```sh
curl -sS "$BASE/rule-sets" -H "X-API-Key: $ADMIN" -H 'Content-Type: application/json' \
  -d '{"base_version":1,"change_note":"Test a shorter card window","changes":{"velocity_count":{"parameters":{"window_hours":1},"severity":"medium"}}}'
curl -sS "$BASE/rule-sets/3" -H "X-API-Key: $ADMIN"
curl -sS "$BASE/replays" -H "X-API-Key: $WRITER" -H 'Content-Type: application/json' \
  -d '{"baseline":1,"candidate":3}'
curl -sS "$BASE/replays/1" -H "X-API-Key: $WRITER"
curl -sS "$BASE/audit/verify" -H "X-API-Key: $WRITER"
```

The last replay GET shows the original seed report. Substitute the new report ID to see your experiment. To change the active rules locally, use the following command. Activation retires the previous version. To reverse a change, copy the desired earlier settings into a fresh draft and activate it.

```sh
curl -sS -X POST "$BASE/rule-sets/3/activate" -H "X-API-Key: $ADMIN"
```

## Running without containers

From a Python 3.12 virtual environment, install the package at the project root with `python -m pip install -e '.[dev]'`. Use a dedicated PostgreSQL 16 cluster. Supply full postgresql:// URLs. ADMIN_DATABASE_URL is the owner URL with role creation privileges. RUNTIME_PASSWORD sets the password when the checker_runtime role is first created. DATABASE_URL initially points to the owner for seeding. RUNTIME_URL below is the same database using checker_runtime and its password. Keep secrets out of source control.

```sh
export DATABASE_URL="$ADMIN_DATABASE_URL"
alembic upgrade head
python -m scripts.provision
python -m scripts.demo
python -m scripts.create_key reader local-review
export DATABASE_URL="$RUNTIME_URL"
unset ADMIN_DATABASE_URL RUNTIME_PASSWORD
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use direct database connections for migration and setup. A cluster shares login roles across databases. Provisioning preserves any existing checker_runtime password. To start over, use a fresh local project directory with a distinct Compose project name and fresh .env. The original volume remains intact.

## Verification commands

TEST_DATABASE_URL must point to a dedicated test cluster whose owner can create databases and roles. Tests create and remove a uniquely named database. Provisioning creates checker_runtime if absent. Run from the project root.

```sh
ruff check .
ruff format --check .
pytest -q
python -m scripts.golden
python -m scripts.verify_audit
python -m scripts.replay 1 2 --file fixtures/events.jsonl
python -m playwright install chromium
npm install --no-save axe-core@4
python -m scripts.check_ui
```

Omit --file to replay the stored event stream. Keep event keys unique in fixture files. For the static dashboard, run `python -m scripts.export` on a clean seeded database. It writes docs/index.html and docs/replay.json. Administrative key creation can add audit rows to a later export. The bundled HTML records the original seed before any keys were issued.

## Publication checklist

Review every line and the synthetic fixtures before publication. The static HTML has no service calls, keys or write controls. For a separate hosted API, create an isolated database, apply the migrations and seed with fresh credentials. Run the API with READ_ONLY=1 and only a reader key issued. Publish only the intended reader key. Test from a signed-out browser and check all write routes are denied. A sleeping host may delay the first API request. The static demo has no server cold start. Verify current provider terms and configure a spending alert before considering paid infrastructure.
