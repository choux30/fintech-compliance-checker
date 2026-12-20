from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

KINDS = {
    "deposit": "in",
    "withdrawal": "out",
    "transfer": "out",
    "card_payment": "out",
    "refund": "in",
}
Money = Annotated[int, Field(strict=True, ge=1, le=10**12)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
Party = Annotated[str, StringConstraints(pattern=r"(?i)^demo[ -]+[a-z -]{2,48}$")]
Ref = Annotated[str, StringConstraints(pattern=r"^BEN-[A-Z0-9]{2,12}$")]
Kind = Literal[
    "deposit",
    "withdrawal",
    "transfer",
    "card_payment",
    "refund",
    "account_opened",
    "limit_changed",
    "beneficiary_added",
    "address_changed",
    "dormant_reactivated",
]
Currency = Literal["USD", "EUR"]
Severity = Literal["low", "medium", "high"]
Window = Annotated[int, Field(strict=True, gt=0, le=8760)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Event(Strict):
    idempotency_key: str = Field(pattern=r"^SYN-[A-Za-z0-9_-]{1,70}$")
    account_id: str = Field(pattern=r"^SYN-[0-9]{4}$")
    event_type: Kind
    occurred_at: AwareDatetime
    direction: Literal["in", "out"] | None = None
    amount_cents: Money | None = None
    currency: Currency | None = None
    counterparty_name: Party | None = None
    counterparty_account_ref: Ref | None = None
    old_limit_cents: Money | None = None
    new_limit_cents: Money | None = None

    @field_validator("occurred_at")
    @classmethod
    def utc(cls, v):
        from datetime import UTC

        return v.astimezone(UTC)

    @model_validator(mode="after")
    def shape(self):
        kind = self.event_type
        if kind in KINDS:
            if not self.amount_cents or not self.currency or self.direction != KINDS[kind]:
                raise ValueError("Supply positive cents, currency and matching direction")
        elif any(
            x is not None
            for x in (self.amount_cents, self.currency, self.direction, self.counterparty_name)
        ):
            raise ValueError("Account events cannot contain payment details")
        if kind == "beneficiary_added" and not self.counterparty_account_ref:
            raise ValueError("Supply beneficiary reference")
        if kind == "limit_changed":
            if not (self.old_limit_cents and self.new_limit_cents):
                raise ValueError("Supply both limits")
        elif self.old_limit_cents or self.new_limit_cents:
            raise ValueError("Limits apply only to limit changes")
        return self


class Action(Strict):
    action: Literal["assign", "note", "clear", "escalate"]
    reason: Text | None = None
    assignee: Annotated[str, StringConstraints(pattern=r"^Desk-[A-Z]$")] | None = None

    @model_validator(mode="after")
    def required(self):
        if self.action == "assign" and not self.assignee:
            raise ValueError("Assignment requires a desk")
        if self.action != "assign" and not self.reason:
            raise ValueError("Provide a reason")
        if self.action != "assign" and self.assignee:
            raise ValueError("Use assign to change the desk")
        return self


class Patch(Strict):
    parameters: dict | None = None
    enabled: Annotated[bool, Field(strict=True)] | None = None
    severity: Severity | None = None


class Draft(Strict):
    base_version: int = Field(gt=0)
    change_note: Text
    changes: dict[str, Patch] = Field(min_length=1, max_length=8)


class Replay(Strict):
    baseline: int = Field(gt=0)
    candidate: int = Field(gt=0)
