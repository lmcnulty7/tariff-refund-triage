# Walkthrough 11: Section 122 refund deadlines

All entry data is synthetic. Figures are from the run with analysis date 2026-12-20. The rulings, the options and four worked examples are in [../domain/12_section_122_refunds.md](../domain/12_section_122_refunds.md).

## What this module does, and what it refuses to do

Where Section 122 refunds stand, from the court documents read on 2026-12-21: the Court of International Trade held the surcharge unlawful on 2026-05-07, but ordered refunds for three importers only, and the Federal Circuit stayed that judgment on 2026-06-11 while it hears the appeal. No refund process exists for any other importer. The dates below show what can still be done to keep a possible refund alive. They do not mean a refund is due.

So the module does not add Section 122 duty to any "recoverable" number. It answers a narrower question: for each entry that paid the surcharge, what can still be done, and by which day? Result: $9.9M of Section 122 duty on 1,214 entries is in dispute and none of it has liquidated yet: the first is scheduled for 2027-01-01, and 119 entries ($863K) liquidate within 30 days.

## Files

| File | What it is |
|---|---|
| `config/s122_rules.yaml` | Litigation status as dated items, the options with owner, source, confidence and caveat, and the next step per entry state |
| `src/analytics/s122_calendar.py` | `load_rules`, `entry_state`, `dates_for`, `build`, `action_list`, `liquidating_soon`, `summary`, `by_month` |
| `tests/test_s122_calendar.py` | State edges, dates worked by hand, reconciliation with the warehouse, the router, the drawback ledger and the triage |
| `data/raw/s122/` | The two trade court opinions and the appeals court stay order |

## Step 1: is the duty in dispute at all? (`entry_state`)

The surcharge ran from 2026-02-24 to 2026-07-23. An entry dated outside those days that still carries the surcharge is a filing error. A further $202K on 100 entries was charged outside the surcharge's dates. That is a filing error, never owed, and the correction router already lists it. A test checks that this split equals the router's out-of-window check, entry for entry and dollar for dollar, so the two modules cannot drift apart.

## Step 2: every date on one row (`dates_for`)

- **Extension request:** the day before the scheduled liquidation date. Until an entry liquidates, CBP can still liquidate it without the surcharge.
- **Protest:** liquidation date plus 180 days. Before liquidation the date is projected from the scheduled date and marked as such.
- **Court action:** entry date plus two years, the same conservative reading the IEEPA triage uses.

The windows are not typed again in the new rules file. `load_rules` reads the 180 days from `config/correction_rules.yaml` and the two years from `config/refund_rules.yaml`, so each sourced value lives in one place.

## Step 3: one next step (`build`)

| State | Next step |
|---|---|
| Not liquidated, or already extended | Ask CBP to extend liquidation |
| Scheduled date reached | Protest after liquidation |
| Liquidated 180 days or less ago | Protective protest |
| Liquidated more than 180 days ago | Court action |
| Charged outside the window | Correct the filing (the router's tool and date) |

On this data no entry in dispute has liquidated yet, so every next step is an extension request:

| Entry state | Next step | Entries | Section 122 duty | Earliest date |
|---|---|---:|---:|---|
| Not liquidated | Ask CBP to extend liquidation | 1,156 | $9.4M | 2026-12-31 |
| Liquidation extended | Ask CBP to extend liquidation | 58 | $509K | 2027-12-30 |
| Charged outside the window | Correct the filing | 100 | $202K | 2026-12-24 |

One thing the full row shows that the next step does not: for an entry whose liquidation is already extended into 2028, the two-year court deadline arrives before any protest deadline could.

## Confidence is a column

The dates are arithmetic and certain. Whether a step works is not, and the rules file says so per option:

| Option | Who acts | By when | Confidence it works |
|---|---|---|---|
| Ask CBP to extend liquidation | Importer (the broker files the request) | the day before the scheduled liquidation date | medium |
| File a protective protest | Broker or counsel | 180 days after liquidation | low |
| Court action | Importer with counsel | two years after the duty was deposited | medium |
| Drawback instead | Importer | five years after import | high |

A protest is marked low. The deadline is firm, but the ruling came under 28 U.S.C. 1581(i), not through a denied protest, and nothing read says a protest preserves a Section 122 refund. A test fails if anything taken from a news report is marked above low.

## Links to the other modules

- **Drawback:** $89K of the disputed duty is already on claimable drawback designations. That money comes back at 99% whatever the courts decide. The drawback page shows $105K for Section 122: the other $16K sits on entries charged outside the surcharge's dates, a filing error to correct before any claim.
- **IEEPA:** 108 of the entries in dispute also carry IEEPA duty. All of them are on the "Review filing first" route, not a ready CAPE claim: the IEEPA period ended the day before the surcharge began, so IEEPA duty on an entry that owes the surcharge was filed outside its dates. If a CAPE declaration for one is accepted, CBP sets liquidation 45 days out, which moves every date on the row. A test checks that the two sets coincide.
- **Corrections:** entries charged outside the window keep their router tool and date.

## Questions to expect

- "Is Section 122 duty refundable?" Not today for most importers. The trade court held it unlawful and ordered refunds for three plaintiffs; the appeals court stayed that. I list it as duty in dispute with the dates that keep a refund possible.
- "Why not just protest everything?" A protest has a firm deadline but an uncertain effect here, and it only exists after liquidation. Asking for an extension of liquidation comes earlier and keeps the simplest outcome open. The list shows both dates.
- "What would you tell a client this week?" Which entries liquidate in the next 30 days (119 entries, $863K), that the choice between extension, protest and suing is counsel's, and that surcharge charged outside its dates should be corrected now.
- "What did you verify yourself?" Both trade court opinions, read in full from the court's own site. The appeals court stay order, also read in full, but from a copy on a commentary site, so the rules file holds it at medium confidence. The class action is from a news report and marked low confidence.

**Where the page sits (D101, D102).** The calendar is reached from the 2026 tariffs page, which shows the surcharge beside the other 2026 programs; the menu marks "2026 tariffs" while the calendar is open. Directly under its headline the page carries one sentence from `status.reader_short` in `config/s122_rules.yaml`: the ruling is on appeal and on hold, and importers that did not sue have no refund process yet. The longer status note and the dated litigation items sit lower, in "Where the litigation stands".

**The page's name (D107).** The page is called "Section 122 refund deadlines" in the menu trail, its heading, its browser title, every link and the README, so it is not confused with the filing calendar. The module (`src/analytics/s122_calendar.py`), its output files and the page's address (`/section122.html`) keep their names: they are code and published addresses, not what a reader sees.
