import json
import re
from collections import Counter
from pathlib import Path

from generator.generate import files, generate
from scripts.golden import golden


def test_committed_bytes():
    for name, data in files().items():
        assert Path("fixtures", name).read_bytes() == (data + "\n").encode()


def test_label_counts():
    accounts, events, labels = generate()
    assert len(accounts) == 200 and len(events) == len(labels) == 5000
    assert (events[-1].occurred_at.date() - events[0].occurred_at.date()).days == 89
    assert Counter(k for keys in labels.values() for k in keys) == dict(
        amount_threshold=125,
        velocity_count=25,
        velocity_sum=25,
        watchlist_match=25,
        dormant_reactivation=40,
        account_event_sequence=25,
        new_beneficiary_large_transfer=25,
        structuring_pattern=25,
    )


def test_synthetic():
    accounts, events, _ = generate()
    assert all(
        re.fullmatch("SYN-[0-9]{4}", a["id"]) and a["holder_name"].startswith("Demo ")
        for a in accounts
    )
    assert all(
        e.counterparty_name is None or e.counterparty_name.lower().startswith("demo")
        for e in events
    )


def test_golden():
    assert golden() == json.loads(Path("fixtures/golden_corpus.json").read_text())
