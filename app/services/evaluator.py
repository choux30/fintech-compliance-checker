from pydantic import model_validator

from app.schemas import Severity, Strict

from .rules import (
    account_event_sequence,
    amount_threshold,
    dormant_reactivation,
    new_beneficiary_large_transfer,
    structuring_pattern,
    velocity_count,
    velocity_sum,
    watchlist_match,
)

VERSION = "1.0.0"
LEVELS = ["low", "medium", "high"]
TEMPLATES = {
    m.__name__.split(".")[-1]: m
    for m in (
        amount_threshold,
        velocity_count,
        velocity_sum,
        structuring_pattern,
        dormant_reactivation,
        new_beneficiary_large_transfer,
        watchlist_match,
        account_event_sequence,
    )
}


class Rule(Strict):
    rule_key: str
    severity: Severity
    enabled: bool = True
    parameters: dict

    @model_validator(mode="after")
    def validate_template(self):
        self.parameters = TEMPLATES[self.rule_key].Params(**self.parameters).model_dump()
        return self


def defaults():
    levels = ["medium", "low", "high", "high", "medium", "high", "high", "medium"]
    return [
        Rule(rule_key=k, severity=s, parameters={}) for k, s in zip(TEMPLATES, levels, strict=True)
    ]


def compile_rules(rules):
    return [
        (r, TEMPLATES[r.rule_key].check, TEMPLATES[r.rule_key].Params(**r.parameters))
        for r in rules
    ]


def evaluate(event, history, compiled):
    """History contains earlier submissions only. Never use a future occurrence."""
    history = [
        x
        for x in history
        if x.account_id == event.account_id and x.occurred_at <= event.occurred_at
    ]
    rows = []
    for rule, check, params in compiled:
        answer = check(event, history, params) if rule.enabled else None
        outcome, reason, values = answer or (
            "not_applicable",
            f"{event.event_type} lacks matching inputs or history."
            if rule.enabled
            else "Rule disabled for this version.",
            {},
        )
        rows.append(
            dict(
                rule_key=rule.rule_key,
                severity=rule.severity,
                outcome=outcome,
                reason_text=reason,
                observed_values=values,
                parameters=rule.parameters,
            )
        )
    return rows


def flags(rows):
    return [r["rule_key"] for r in rows if r["outcome"] == "flag"]
