# Walkthrough 9: the correction router

All entry data is synthetic and the brokers are fictional. Figures are from the run with analysis date 2026-12-20. The rules and worked examples are in [../domain/11_post_entry_corrections.md](../domain/11_post_entry_corrections.md).

## What this module does

The validation checks say "this line is wrong". The router says what to do about it: how many dollars the error moves and in which direction, which tool can still fix it, who has to act, and by which day. Result: $1.78M of overpaid duty can still be recovered and $1.85M of underpaid duty still has to be put right, on 1,662 entry lines. Another 514 lines need a correction that changes no duty, and 1,193 can no longer be corrected on the entry and are fixed at source. 153 lines have a filing deadline within 30 days, 109 of them with duty at stake. $1.70M of overpaid duty on 1,227 lines can no longer be recovered: the entries liquidated more than 180 days ago, or the one-year USMCA claim period has ended.

How the dollars are rounded: money to recover is rounded down and money owed or lost is rounded up, so no figure on the page flatters the result (`usd(..., toward=...)` in `src/deliver/metrics.py`).

## Files

| File | What it is |
|---|---|
| `config/correction_rules.yaml` | Windows, what each check means, the tool by error direction and entry state, owners, sources |
| `src/analytics/corrections.py` | `Pricer`, `duty_impact`, `psc_last_day`, `entry_state`, `route`, `build`, `action_list`, `psc_requests`, `broker_error_rates` |
| `tests/test_corrections.py` | Window edges, the decision table cell by cell, hand-worked duty impacts, output reconciliation |
| `src/synth/generate.py` | Keeps `scheduled_liquidation_date`; assigns `broker_id` by mode of transport |

## Step 1: how much, and which way (`duty_impact`)

The line is priced twice with the duty stack engine: once as filed and once with the one field corrected. `Pricer.rate_pct` is the column 1 rate (zero when entered free under USMCA) plus every stack layer except IEEPA. Changing one field at a time means two errors on a line do not contaminate each other.

- Wrong origin: same product and date, the declared origin against the part master's. A lamp declared as Vietnam (12.5% forced-labor duty) that is really Indian (10%) is 2.5 points overpaid.
- Wrong HTS: the same origin and date, the filed code against the part master's.
- Duplicate line: the whole line's duty except IEEPA.
- Value mismatch: the difference between entered and invoice value at the line's rate. Undervalued means duty owed.
- The four stack checks carry their own amount: three are duty paid and not owed, one is duty owed and not paid.
- A missed USMCA claim is the base duty.

The sign is the direction: plus is an overpayment (a refund), minus is an underpayment (duty owed, and a penalty risk if left).

## Step 2: which tool (`entry_state`, `route`)

`psc_last_day` is the earlier of entry date + 300 days and scheduled liquidation less 15 days; with an extension only the 15-day rule applies. `entry_state` puts an entry in one of four states: inside the PSC window, past it but not liquidated, liquidated inside the 180-day protest period, or final. The routing table in the YAML then picks the tool by direction and state. A missed USMCA claim skips the table: it is a 1520(d) claim while one year from importation has not passed, whatever the entry's state.

The correction the research review prompted: "missed the PSC window, so protest" is only right for an overpayment. An underpayment goes to a prior disclosure, and a missed USMCA claim is never a PSC because CBP lists the 1520(d) indicator among the fields a PSC cannot change.

## Step 3: who and when

Each tool carries an owner in the rules file: the broker files a PSC and the importer approves; the importer requests an extension; a protest goes through the broker or counsel; a prior disclosure is the importer's decision with its adviser. Deadlines: the last PSC day; the day before scheduled liquidation for an extension request; liquidation + 180 days for a protest; entry + 1 year for a 1520(d) claim; none for a prior disclosure.

`action_list` reuses the refund list's ordering (`deadline_bucket`, then dollars), so a small correction due tomorrow ranks above a large one due in March.

## Two brokers per importer

Each importer uses one broker for land-border entries and one for ocean entries, assigned from the port with no random draw. That makes the request sheet (`psc_requests_by_broker.csv`) and the error-rate table meaningful: the three land-border brokers show 100, 98 and 63 missed USMCA claims per 1,000 lines, and the ocean brokers none, because the land border is where USMCA goods enter. The finding is a property of the synthetic setup, but it is the kind of table that tells a client which broker instruction to fix.

## What stays out, and why

- IEEPA: CBP does not accept a PSC as an IEEPA refund request. Those dollars are in the refund triage. Where an entry has both, the note says to file the PSC before the CAPE declaration.
- Header totals that do not reconcile: the same event as a duplicate line.
- Near-duplicate parts: a part-master fix.

## Questions to expect

- "An entry was filed 290 days ago and is scheduled to liquidate in 20 days. Can it take a PSC?" The 300-day limit has 10 days left, but 15 days before liquidation was 5 days ago, and the earlier limit decides. The window is closed; an overpayment needs an extension request or a protest after liquidation.
- "The client underpaid and the entry has liquidated. Protest?" No. A protest recovers money; this is duty owed. The route is a prior disclosure, before CBP opens an investigation.
- "Why not a PSC for the missed USMCA claim?" CBP's PSC page lists the 1520(d) indicator among data a PSC cannot change. The claim has its own one-year window.
- "How did you get the dollars?" The same engine that prices every line, run twice with one field changed.
- "What would real data add?" Payment status, PSC history and reason codes, reconciliation flags and the importation date.
