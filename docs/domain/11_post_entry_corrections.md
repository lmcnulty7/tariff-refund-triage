# Correcting an entry after filing: PSC, protest, 1520(d), prior disclosure

All entry data in this project is synthetic, and the brokers are fictional. The rules below are real and were read on 2026-12-20 from the sources cited; copies are in `data/raw/corrections/`. The machine-readable version is `config/correction_rules.yaml`.

## Key facts

- **Post summary correction (PSC).** The way to correct an entry summary electronically before it liquidates. It can be filed "within 300 days from the date of entry and up to 15 days of the scheduled liquidation date, whichever date is earlier" [1]. A PSC is a new entry summary: it is not processed until fully paid, and since 2026-08-05 an increase is paid by ACH at filing or billed at liquidation, with no further PSC on the entry until then [2]. A different broker may file it if authorized by the same importer of record [1].
- **Extension.** If CBP has approved an extension of liquidation, the 300-day limit no longer applies, but the PSC must still be filed 15 days before the scheduled liquidation date [1]. An importer may ask for an extension in writing before the period expires, for good cause; each extension is up to one year, three years in total [3].
- **After liquidation a PSC is not possible.** CBP: "If it's liquidated the filers options to correct the entry summary is to file a prior disclosure or a protest" [1].
- **Protest.** Within 180 days after liquidation [4]. It is the route for an overpayment on a liquidated entry.
- **Prior disclosure.** Telling CBP about a violation "before, or without knowledge of, the commencement of a formal investigation", with tender of the duty lost [5]. It is the route for an underpayment once a PSC is no longer possible. It has no filing deadline; its benefit ends when CBP opens an investigation.
- **CBP's own reliquidation.** Within 90 days of liquidation CBP may reliquidate on its own initiative, or when an interested party brings an error to its attention [6]. It is not something the importer files.
- **A USMCA claim that was not made is never a PSC.** The trade agreement (19 U.S.C. 1520(d)) indicator is on CBP's list of data a PSC cannot change [1]. The route is a post-importation claim "within 1 year after the date of importation", which returns excess duties and merchandise processing fees; USMCA is covered through section 4531 [7].
- **IEEPA duty is separate.** "Filers are prohibited from initiating an IEEPA duty refund request by filing a PSC"; PSCs for any other issue "should be filed prior to submitting a CAPE declaration", and an accepted declaration sets an unliquidated entry to liquidate 45 days later [8].

## The decision table

| Error | Unliquidated, inside the PSC window | Unliquidated, past the window | Liquidated 180 days or less | Liquidated over 180 days |
|---|---|---|---|---|
| Overpayment | PSC | Extension request, then PSC; otherwise protest after liquidation | Protest | Closed |
| Underpayment | PSC with payment | Prior disclosure | Prior disclosure (CBP may reliquidate in the first 90 days) | Prior disclosure |
| USMCA claim not made | 1520(d) claim | 1520(d) claim | 1520(d) claim, within one year of importation | Closed after one year |
| No duty change (missing manufacturer ID) | PSC | Fix at source | Fix at source | Fix at source |

Two cells are inferences and carry medium confidence in the rules file: an extension request to make room for a PSC is CBP's discretion, and prior disclosure for an unliquidated entry past the PSC window follows from reading [1] and [5] together.

## How it shows up in the data

- `entry_header.scheduled_liquidation_date` is the date ACE has scheduled the entry to liquidate; the PSC window is counted back from it. `broker_id` says which of the importer's two brokers filed the entry.
- `outputs/correction_candidates.csv` has one row per correctable exception: the field, the value filed, the corrected value, the signed duty impact (plus is duty to recover, minus is duty owed), the tool, the owner, the last day and the days left.
- `outputs/correction_action_list.csv` is the same list ranked by deadline, then dollars. `outputs/psc_requests_by_broker.csv` is the sheet a client sends each broker.

## Worked examples (rows of the action list, analysis date 2026-12-20)

| Entry, line | Error | Entry state | Arithmetic | Tool and last day |
|---|---|---|---|---|
| CR5-0102680-0, 7 | Duplicate line, $6,947 of duty paid twice | Entered 2026-02-24, scheduled to liquidate 2027-01-15 | Entry + 300 days = 2026-12-21; scheduled liquidation less 15 = 2026-12-31; the earlier is 2026-12-21 | PSC, 1 day left |
| NB7-0107384-2, 1 | Origin filed as India, part master says Germany; $175 overpaid | Entered 2026-02-26, scheduled 2027-01-15 | Entry + 300 = 2026-12-23; less 15 = 2026-12-31 | PSC by 2026-12-23 |
| CR5-0106181-5, 4 | Section 122 duty on an entry outside its window, $7,709 not owed | Entered 2026-02-02, scheduled 2026-12-25 | Entry + 300 = 2026-11-29 and less 15 = 2026-12-10: the window closed on 2026-11-29 | Extension request before 2026-12-25, then PSC; otherwise protest after liquidation |
| CR5-0102434-2, 3 | Entered value $58,813 against an invoice of $45,913.67; $2,270 overpaid | Entered 2025-08-12, liquidated 2026-06-26 | Liquidation + 180 days = 2026-12-23 | Protest, 3 days left |
| NB7-0119478-8, 7 | USMCA claim not made, $2,490 of base duty | Entered 2025-12-24 | Entry + 1 year = 2026-12-24 | 1520(d) claim, 4 days left; a PSC cannot make this change |

## Common mistakes this guards against

- Sending every missed PSC to a protest. That is right for an overpayment only; an underpayment after the window is a prior disclosure.
- Filing a PSC to claim USMCA after the fact.
- Counting the 300 days and forgetting the 15-day rule (or the reverse): whichever comes first decides.
- Filing a CAPE declaration first, which starts a 45-day liquidation clock on the entry and leaves less room for the PSC.
- Using a PSC to ask for an IEEPA refund.

## What is simplified here

- Entry date stands in for the date of importation, and every entry is treated as paid.
- Reason codes, rejected and reverted PSCs, one-PSC-at-a-time, reconciliation entries and suspended AD/CVD entries are not modeled.
- The duty impact isolates one field at a time; where a line has two errors, each is priced on its own.
- The two brokers of an importer share its entry-number prefix; a real second broker would file under its own filer code.

## Sources

1. CBP, Post Summary Corrections (last modified 2026-08-06), https://www.cbp.gov/trade/programs-administration/entry-summary/post-summary-correction
2. CBP, CSMS 69428352, Modifications to the Processing of Post Summary Corrections (2026-08-03); 91 FR 41053, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/4236480
3. 19 CFR 159.12, https://www.law.cornell.edu/cfr/text/19/159.12
4. 19 U.S.C. 1514(c)(3), https://www.law.cornell.edu/uscode/text/19/1514
5. 19 CFR 162.74, https://www.law.cornell.edu/cfr/text/19/162.74
6. 19 CFR 173.3, https://www.law.cornell.edu/cfr/text/19/173.3
7. 19 U.S.C. 1520(d), https://www.law.cornell.edu/uscode/text/19/1520
8. CBP, CSMS 68340863, CAPE Phase 1 (2026-04), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/412cc7f
