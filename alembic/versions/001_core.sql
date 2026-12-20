CREATE TABLE accounts (
 id text PRIMARY KEY, holder_name text NOT NULL, opened_at timestamptz NOT NULL,
 status text NOT NULL, risk_tier text NOT NULL, seed_batch text NOT NULL, archetype text NOT NULL
);
CREATE TABLE events (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, idempotency_key text UNIQUE NOT NULL,
 account_id text NOT NULL REFERENCES accounts, event_type text NOT NULL, direction text,
 amount_cents bigint CHECK(amount_cents>0), currency text, counterparty_name text,
 counterparty_account_ref text, occurred_at timestamptz NOT NULL,
 received_at timestamptz NOT NULL DEFAULT clock_timestamp(), raw_payload jsonb NOT NULL,
 payload_hash text NOT NULL
);
CREATE INDEX event_context ON events(account_id, occurred_at, id);
CREATE TABLE rule_sets (
 version integer PRIMARY KEY, status text NOT NULL CHECK(status IN ('draft','active','retired')),
 created_by text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 activated_at timestamptz, retired_at timestamptz, change_note text NOT NULL,
 base_version integer REFERENCES rule_sets,
 CHECK ((status='draft')=(activated_at IS NULL)), CHECK ((status='retired')=(retired_at IS NOT NULL))
);
CREATE UNIQUE INDEX one_active ON rule_sets(status) WHERE status='active';
CREATE FUNCTION require_active() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM rule_sets WHERE status='active') THEN
   RAISE EXCEPTION 'An active rule set is required';
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER active_required AFTER INSERT OR UPDATE OR DELETE ON rule_sets
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION require_active();
CREATE FUNCTION lifecycle() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND (OLD.version,OLD.created_at,OLD.created_by,OLD.change_note,OLD.base_version)
 IS NOT DISTINCT FROM (NEW.version,NEW.created_at,NEW.created_by,NEW.change_note,NEW.base_version)
 AND ((OLD.status='draft' AND NEW.status='active') OR
 (OLD.status='active' AND NEW.status='retired' AND NEW.activated_at=OLD.activated_at))
 THEN RETURN NEW; END IF;
 RAISE EXCEPTION 'Invalid rule version change';
END $$;
CREATE TRIGGER version_guard BEFORE UPDATE OR DELETE ON rule_sets FOR EACH ROW EXECUTE FUNCTION lifecycle();
CREATE TABLE rules (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, rule_set_id int NOT NULL REFERENCES rule_sets,
 rule_key text NOT NULL CHECK(rule_key IN ('amount_threshold','velocity_count','velocity_sum',
 'structuring_pattern','dormant_reactivation','new_beneficiary_large_transfer','watchlist_match','account_event_sequence')),
 template_type text NOT NULL CHECK(template_type=rule_key), parameters jsonb NOT NULL,
 severity text NOT NULL CHECK(severity IN ('low','medium','high')), enabled boolean NOT NULL,
 explanation_template text NOT NULL, UNIQUE(rule_set_id,rule_key), UNIQUE(id,rule_set_id)
);
CREATE FUNCTION validate_rule_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (SELECT count(*) FROM rules WHERE rule_set_id=NEW.version) <> 8 THEN
   RAISE EXCEPTION 'Incomplete rule snapshot';
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER complete_snapshot AFTER INSERT ON rule_sets
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION validate_rule_snapshot();
CREATE TABLE evaluations (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, event_id bigint NOT NULL UNIQUE REFERENCES events,
 rule_set_id int NOT NULL REFERENCES rule_sets, evaluated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 overall_outcome text NOT NULL CHECK(overall_outcome IN ('flag','pass')), evaluator_version text NOT NULL,
 UNIQUE(id,rule_set_id), UNIQUE(id,event_id)
);
CREATE TABLE rule_outcomes (
 evaluation_id bigint NOT NULL, rule_id bigint NOT NULL, rule_set_id int NOT NULL,
 outcome text NOT NULL CHECK(outcome IN ('pass','flag','not_applicable')),
 observed_values jsonb NOT NULL, reason_text text NOT NULL CHECK(reason_text ~ '[^[:space:]]'),
 PRIMARY KEY(evaluation_id,rule_id),
 FOREIGN KEY(evaluation_id,rule_set_id) REFERENCES evaluations(id,rule_set_id),
 FOREIGN KEY(rule_id,rule_set_id) REFERENCES rules(id,rule_set_id)
);
CREATE TABLE cases (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, account_id text NOT NULL REFERENCES accounts,
 status text NOT NULL CHECK(status IN ('open','in_review','cleared','escalated')),
 severity text NOT NULL CHECK(severity IN ('low','medium','high')),
 opened_at timestamptz NOT NULL DEFAULT clock_timestamp(), closed_at timestamptz,
 close_reason text, assigned_to text,
 CHECK((status IN ('cleared','escalated'))=(closed_at IS NOT NULL)),
 CHECK(closed_at IS NULL OR (close_reason IS NOT NULL AND close_reason ~ '[^[:space:]]'))
);
CREATE UNIQUE INDEX one_open ON cases(account_id) WHERE closed_at IS NULL;
CREATE TABLE case_events (
 case_id bigint REFERENCES cases, event_id bigint UNIQUE NOT NULL, evaluation_id bigint NOT NULL,
 attached_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(case_id,event_id),
 FOREIGN KEY(evaluation_id,event_id) REFERENCES evaluations(id,event_id)
);
CREATE TABLE case_actions (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, case_id bigint NOT NULL REFERENCES cases,
 action text NOT NULL CHECK(action IN ('assign','note','clear','escalate')), actor text NOT NULL,
 reason_text text NOT NULL CHECK(reason_text ~ '[^[:space:]]'), assignee text,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE audit_log (
 sequence bigint PRIMARY KEY, prev_hash text NOT NULL, row_hash text UNIQUE NOT NULL,
 entity_type text NOT NULL, entity_id text NOT NULL, action text NOT NULL,
 actor text NOT NULL, details jsonb NOT NULL, created_at timestamptz NOT NULL
);
CREATE INDEX audit_entity ON audit_log(entity_type,entity_id);
CREATE TABLE audit_tip(singleton boolean PRIMARY KEY CHECK(singleton), n bigint NOT NULL, digest text NOT NULL);
INSERT INTO audit_tip VALUES(true,0,repeat('0',64));
CREATE FUNCTION advance_tip() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 UPDATE public.audit_tip SET n=NEW.sequence,digest=NEW.row_hash WHERE n=NEW.sequence-1 AND digest=NEW.prev_hash;
 IF NOT FOUND THEN RAISE EXCEPTION 'Audit discontinuity'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER audit_link AFTER INSERT ON audit_log FOR EACH ROW EXECUTE FUNCTION advance_tip();
CREATE TABLE api_keys (
 key_hash text PRIMARY KEY, role text NOT NULL CHECK(role IN ('reader','writer','admin')),
 actor text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(), revoked_at timestamptz
);
CREATE TABLE labels (idempotency_key text PRIMARY KEY REFERENCES events(idempotency_key), positives jsonb NOT NULL);
CREATE SCHEMA sandbox;
CREATE TABLE sandbox.replay_runs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, corpus text NOT NULL, baseline int REFERENCES rule_sets,
 candidate int REFERENCES rule_sets, started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 finished_at timestamptz, summary jsonb
);
CREATE TABLE sandbox.replay_outcomes (
 replay_run_id bigint REFERENCES sandbox.replay_runs, event_id text NOT NULL,
 baseline_outcome text NOT NULL,candidate_outcome text NOT NULL,flipped boolean NOT NULL,
 flip_reason text NOT NULL, PRIMARY KEY(replay_run_id,event_id)
);
CREATE FUNCTION immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Append-only table'; END $$;
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['events','rules','evaluations','rule_outcomes','case_actions','case_events','audit_log','labels']
 LOOP
 EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION immutable()',t);
 EXECUTE format('CREATE TRIGGER no_truncate BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION immutable()',t);
 END LOOP;
END $$;
