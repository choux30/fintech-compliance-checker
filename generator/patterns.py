from datetime import timedelta


def inject(i, rows, positives):
    # Place deliberate patterns near the end, leaving ordinary traffic as background.
    group = (i // 5) % 8
    end = rows[-1]["occurred_at"]

    def place(back, kind, cents=None, labels=(), **extra):
        row = rows[-1 - back]
        key = row["idempotency_key"]
        row.clear()
        row.update(
            idempotency_key=key,
            account_id=f"SYN-{i + 1:04}",
            event_type=kind,
            occurred_at=end - timedelta(minutes=back * 15),
            **extra,
        )
        if cents:
            row.update(
                direction="in" if kind == "deposit" else "out", currency="USD", amount_cents=cents
            )
        positives[key].extend(labels)

    if group == 0:
        for j in range(3):
            place(j, "deposit", 149999, ["structuring_pattern"] if j == 0 else [])
    elif group == 1:
        place(
            0,
            "transfer",
            380000,
            ["watchlist_match", "amount_threshold"],
            counterparty_name="Demo Veyra Quill" if i % 2 else "DEMO-ASTER WISP",
        )
    elif group == 2:
        for j in range(3):
            place(2 - j, "withdrawal", 199999 + j)
    elif group == 3:
        place(1, "beneficiary_added", counterparty_account_ref="BEN-ARC")
        place(
            0,
            "transfer",
            315000,
            ["new_beneficiary_large_transfer", "amount_threshold"],
            counterparty_account_ref="BEN-ARC",
            counterparty_name="Demo Arc Loom",
        )
    elif group == 4:
        for j in range(4):
            place(j, "card_payment", 4625, ["velocity_count"] if j == 0 else [])
    elif group == 5:
        place(1, "address_changed")
        place(
            0,
            "limit_changed",
            labels=["account_event_sequence"],
            old_limit_cents=50000,
            new_limit_cents=95000,
        )
    elif group == 6:
        place(1, "transfer", 360000, ["amount_threshold"])
        place(0, "transfer", 365000, ["amount_threshold", "velocity_sum"])
    else:
        place(0, "withdrawal", 275000, ["amount_threshold"])
