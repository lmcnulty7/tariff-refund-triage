# Tariff Refund Triage: one-page summary

*One-page summary. All entry-level data is synthetic; regulatory facts are sourced.*

**The one-line version.** {{headline_sentence}} I built a pipeline that takes an importer's customs entry data, finds every dollar of IEEPA duty at line level, puts each entry on a route (claim in CAPE now {{route_cape_duty}}, wait for the CAPE class phase {{route_class_duty}}, review the filing first {{route_review_duty}}), and ranks the work. All three importers are synthetic.

**How the work is ranked.** Deadline first, dollars second: everything due within 7 days, then 8 to 30, 31 to 90, over 90, then entries with no deadline yet. Inside each group, the largest refund goes first. A small entry due tomorrow beats a big one due in two weeks, because a missed CAPE cutoff moves the entry to a protest or a court case, which is slower and costs more, while the big one still has time.

**Why it matters.** The Supreme Court struck down the IEEPA tariffs on 2026-02-20. Refunds are not automatic: CAPE takes unliquidated entries and entries liquidated within 80 days. Older entries needed a court case until 2026-12-18, when the Court of International Trade ordered the same relief for every importer in the class; CBP now has about 90 days to open that filing. Liquidation kept running, so every week money moves from the route that is open to the one that is not open yet.

**Three things to walk through.**

1. **Domain to data.** The 7501 has no "IEEPA" label: the duty sits on Chapter 99 numbers reported ahead of the product's HTS. I researched every IEEPA heading (9903.01 and 9903.02), checked each against the live HTS, and join on it. China stacked fentanyl and reciprocal duties on top of Section 301; the EU, Japan and Korea had a 15% all-in rule; USMCA-claimed goods from Canada and Mexico were exempt from the fentanyl duties.
2. **Rules as configuration.** Recovery paths live in one YAML file with a source URL and confidence for each rule. The engine is about 100 lines of Python: first match wins, and the deadline is a basis date plus days. When the court ordered class relief on a Friday, the change was one new rule in the file and a rerun: {{what_moved_sentence}}
3. **Trust the data before filing.** {{trust_sentence}} The checks cover origin vs part master, HTS consistency, invoice value, duplicates, missing manufacturer ID, IEEPA duty lines missing or out of their dates, missed USMCA claims and rapidfuzz near-duplicate parts. {{dq_flagged}} of IEEPA duty sits on {{dq_flagged_entries}} entries with a flag to clear before filing. The misses are designed: subtle undervaluation below the tolerance, and re-keyed part codes.

**The 2026 stack.** {{stack_sentence}} One rules file with a source per rule, one function that returns the Chapter 99 rows for any product, origin and date, and 32 hand-worked examples as its tests.

**Corrections.** {{corr_headline_sentence}} The router prices each error with the same engine and applies the real rules: a PSC until the earlier of 300 days after entry and 15 days before scheduled liquidation, a protest within 180 days after liquidation for overpayments, a prior disclosure for underpayments, and a 1520(d) claim, never a PSC, for a missed USMCA claim. Output is a ranked list and a request sheet per broker.

**Drawback.** {{dbk_headline_sentence}} The ledger applies the rules that decide the dollars: per-unit averaging and the lesser-of limit for substitution, no substitution to Canada or Mexico, direct identification by lot instead, and no entry line split between the two methods. {{drawback_bridge_sentence}}

**Section 122.** {{s122_headline_sentence}} The court held the surcharge unlawful for three importers only and the ruling is stayed, so the output is a calendar: last day to ask for an extension of liquidation, protest deadline, court deadline, and the drawback alternative, per entry. Surcharge charged outside its dates is split off as a filing error.

**Also in the box.** USMCA utilization ({{fta_overpaid}} base duty overpaid), a landed-cost scenario model, a DuckDB warehouse with every SQL file transpiled to T-SQL, a two-page Streamlit app, a static site (home page, four topic pages) with a full report behind it, a client memo, and Power BI, Alteryx and Power Automate build guides I am rebuilding by hand.

**What I would do next with real data.** Pull ACE reports ES-003 and ES-022 instead of synthetic tables, add Section 232 and the product carve-outs, estimate refund interest, and connect the action list to an approval flow so high-value entries get reviewed before filing.

**Honest limits.** Synthetic data, so the scorecard proves the checks work as designed, not their real-world hit rate. The CIT accrual date is unsettled (I use the conservative deposit date). The class route is not open yet and the government reserved its appeal rights, so each entry keeps its earlier protest or court deadline as a fallback. {{rules_as_of_note}}
