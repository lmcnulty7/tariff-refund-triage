# Section 122: where refunds stand and what keeps one possible

All entry data in this project is synthetic. The rulings and deadlines below are real; the court documents were read on 2026-12-21 (copies in `data/raw/s122/`) and the rules live in `config/s122_rules.yaml`. The surcharge itself (dates, heading, exemptions) is covered in [10_tariff_stack_2026.md](10_tariff_stack_2026.md).

## Key facts

- **The surcharge.** Proclamation 11012 imposed a 10% surcharge under Section 122 of the Trade Act of 1974 from 2026-02-24 [3]. The statute allows such a surcharge "for a period not exceeding 150 days" unless Congress extends it [4]; the last full day was 2026-07-23.
- **Held unlawful, for three importers.** On 2026-05-07 the Court of International Trade held: "Proclamation No. 11012 is invalid, and the tariffs imposed on Plaintiffs are unauthorized by law" [1]. It entered a permanent injunction and ordered refunds with interest for the State of Washington, Burlap and Barrel, and Basic Fun only. It declined a universal injunction and dismissed the other 23 state plaintiffs for lack of standing. One judge dissented [1].
- **How the case got to court.** Jurisdiction was 28 U.S.C. 1581(i), a direct challenge, not a denied protest [1]. The government did not contest the court's authority to order reliquidation for prevailing plaintiffs after a final decision [1].
- **Stayed on appeal.** The government appealed on 2026-05-08. The trade court refused a stay on 2026-05-20 [2]. The Federal Circuit granted one on 2026-06-11, finding the government likely to succeed, so even the three importers keep paying until the appeal is decided [3]. The order was read from a copy on a commentary site, not from the court's own site, so the rules file holds it at medium confidence.
- **Liquidation is the hinge.** The trade court noted that refunds "in the normal course of liquidation" are consistent with its judgment and that CBP may extend liquidation for up to three years [2]. An entry that has not liquidated can still be liquidated without the surcharge if the ruling stands. An entry that has liquidated needs something more.
- **No process for anyone else.** No CBP message on Section 122 refunds or protests was found. A proposed class action for all importers that paid the surcharge was reported in the first week of December 2026; it is not certified, and the complaint was not read (confidence low) [5].

## What an importer can do, per entry

| Option | By when | Who | Confidence it works |
|---|---|---|---|
| Ask CBP to extend liquidation (19 CFR 159.12) | Before the scheduled liquidation date | Importer; the broker files the request | Medium: CBP's decision, and good cause is not settled |
| File a protective protest (19 U.S.C. 1514) | 180 days after liquidation | Broker or counsel | Low: the date is firm, the effect is not; the ruling came under 1581(i) |
| Court action (28 U.S.C. 2636(i)) | Two years after the duty was deposited | Importer with counsel | Medium: the accrual date is unsettled; relief so far went only to those who sued |
| Drawback instead (19 U.S.C. 1313(j)) | Five years after import | Importer | High: 99%, independent of the litigation, but needs an export |

Surcharge filed on an entry outside 2026-02-24 to 2026-07-23 is a different matter. It was never owed, so it is a filing error with an ordinary correction route (post summary correction, extension, or protest), and the correction router handles it.

## How it shows up in the data

- `fct_entry.s122_duty`, `scheduled_liquidation_date`, `liquidation_status`, `liquidation_date`.
- `outputs/s122_calendar.csv`: one row per entry that paid the surcharge, with `in_dispute`, `state`, `next_step`, `next_date`, `extension_request_by`, `protest_deadline_date` (projected until the entry liquidates), `court_action_deadline_date`, `drawback_s122_refund`, `ieepa_refund_pending`, `confidence`.
- `outputs/s122_action_list.csv` ranks the same rows by date, then duty. `outputs/s122_liquidating_30d.csv` is the weekly sheet of entries about to liquidate.

On this data: $9.9M of Section 122 duty on 1,214 entries is in dispute and none of it has liquidated yet: the first is scheduled for 2027-01-01, and 119 entries ($863K) liquidate within 30 days. A further $202K on 100 entries was charged outside the surcharge's dates. That is a filing error, never owed, and the correction router already lists it.

## Worked examples (rows of the calendar, analysis date 2026-12-20)

| Entry | State | Arithmetic | Next step |
|---|---|---|---|
| CR5-0107162-4, $28,124 of surcharge, entered 2026-02-25 | Not liquidated, scheduled 2027-01-15 | Extension request by 2027-01-14 (the day before). If it liquidates: protest by 2027-01-15 + 180 days = 2027-07-14. Court action by 2028-02-25 | Ask CBP to extend liquidation, 25 days left |
| HL2-0112639-3, $23,669, entered 2026-05-13 | Liquidation already extended to 2028-03-31 | Ask again by 2028-03-30. Court action by 2028-05-13, which comes before any protest deadline (2028-09-27) | Hold; the court deadline is the one to watch |
| HL2-0101557-0, $10,966, entered 2026-04-14 | Not liquidated, scheduled 2027-02-26 | $3,288 of the surcharge is already designated on the drawback ledger at 99% | Ask for an extension by 2027-02-25; drawback covers part regardless |
| CR5-0106181-5, $7,709, entered 2026-02-02 | Charged outside the window | Entered 22 days before the surcharge began | Correct the filing (router: extension request, then PSC, by 2026-12-24) |

## Common mistakes this guards against

- Reading the May ruling as a refund for every importer. It covers three, and it is stayed.
- Adding Section 122 duty to a "recoverable" total. It is listed as duty in dispute, with dates.
- Letting entries liquidate unnoticed. Liquidation starts a 180-day clock and removes the simplest way to get the duty back.
- Treating surcharge charged outside its dates as part of the dispute. That is an error to correct now.
- Forgetting that a CAPE declaration on the same entry sets liquidation 45 days out.

## What is simplified here

- Scheduled liquidation dates are synthetic, and real ones move.
- Entry date stands in for the date the duty was deposited.
- Interest is not estimated, and no filing history (protests or extension requests already made) is modeled.
- The calendar does not predict the appeal or the proposed class action.

## Sources

1. Court of International Trade, Slip Op. 26-47, Oregon v. United States (2026-05-07), https://www.cit.uscourts.gov/sites/cit/files/26-47.pdf
2. Court of International Trade, Slip Op. 26-53 (2026-05-20), https://www.cit.uscourts.gov/sites/cit/files/26-53.pdf
3. U.S. Court of Appeals for the Federal Circuit, order of 2026-06-11 in Nos. 2026-1804 and 2026-1805 (nonprecedential), read from a copy of the filed order, https://reason.com/wp-content/uploads/2026/06/Federal-Circuit-Section-122-Stay-Order-1.pdf
4. 19 U.S.C. 2132, https://www.law.cornell.edu/uscode/text/19/2132
5. News report of the proposed class action FFF Associates v. Trump, No. 26-cv-05604 (secondary), https://www.ttnews.com/articles/trump-expired-tariffs-lawsuit
