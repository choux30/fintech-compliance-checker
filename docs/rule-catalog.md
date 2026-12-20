# Rule catalog

All eight templates emit a structured outcome, a sentence and observed values. Event and rule IDs in the API resolve the original payload, version and settings. Each example below comes from the recorded v1 run.

| Template | Default settings | Event | Recorded reason |
|---|---|---:|---|
| amount_threshold | direction out, currency USD, limit_cents 200000 | 331 | Outbound USD 2,409.96 is at or above USD 2,000.00. |
| velocity_count | event_type card_payment, window_hours 2, maximum 3 | 4849 | 4 card payment events in 2h. Maximum allowed is 3. |
| velocity_sum | event_type transfer, currency USD, window_hours 24, limit_cents 650000 | 4795 | 2 transfer event(s) totaled USD 7,250.00 in 24h. Limit is USD 6,500.00. |
| structuring_pattern | event_type deposit, currency USD, limit_cents 150000, band_cents 5000, minimum 3, window_hours 12 | 4985 | 3 payments from USD 1,450.00 up to but below USD 1,500.00 in 12h. Requires 3 including this payment of USD 1,499.99. |
| dormant_reactivation | gap_days 30 | 2404 | 47 full days since the previous payment. Review starts at 30 days. |
| new_beneficiary_large_transfer | currency USD, limit_cents 120000, days 3 | 4747 | USD 3,150.00 to BEN-ARC. Recipient was added within 3 days. Review above USD 1,200.00. |
| watchlist_match | names Demo Veyra Quill and Demo Aster Wisp, normalized true | 4976 | DEMO-ASTER WISP • fictional list match: normalized (2 entries). |
| account_event_sequence | preceding address_changed, window_hours 6 | 4966 | Limit changed from 50,000 to 95,000 cents. Prior address changed events within 6h: 1. |

## Boundary conventions

- Times use UTC. A rolling window includes both endpoints. An event exactly two hours old counts in a two-hour window. One second older falls outside it.
- Context includes only previously ingested events for the same account with occurrence time no later than the current event. Ties follow arrival order. A late arrival leaves earlier decisions intact. Replay processes the stored order or the supplied JSONL order.
- Count, sum and band tests include the current event. Count uses strict greater-than. Amount and sum use greater-than-or-equal. The band includes its lower edge and excludes the upper edge. A payment outside the band cannot trigger that rule.
- Dormancy uses the last monetary event. Account changes do not reset the clock. No earlier payment means insufficient history.
- A new beneficiary must match the transfer reference. A payment of exactly $1,200 passes. The time window includes day three. A limit change must increase the prior limit.
- List checks prefer an exact match. Optional normalization lowercases names, converts hyphens to spaces and collapses whitespace. The list is invented. There is no fuzzy matching.
- Disabled rules and unmatched inputs return not_applicable. An event with no flags passes overall. Missing required event fields fail API validation before evaluation.

## Editing rules

Use the stable template name as the change key. Omitted rule fields carry forward. The names array replaces the entire fictional list. A new version stores a full snapshot. The version view compares it with the previous numbered snapshot and separately records the copy source in base_version. Templates live under app/services/rules. Their check functions render the explanations, and their Params models validate configuration.
