# Memorandum

**To:** Director of Trade Compliance, Northbridge Auto Components LLC (fictional importer)
**Re:** Recovering IEEPA duties and related findings, entries January 2024 to June 2026
**Date:** 2026-11-22

> Illustrative memo built on **synthetic data** for a portfolio project. Northbridge Auto Components is fictional. Regulatory facts are sourced in SOURCES.md. Not legal advice.

## 1. Findings and dollar impact

**Northbridge paid $24.9M in IEEPA duties on 1,425 entries, and all of it is recoverable on paper; $8.7M has a filing deadline within 90 days, $3.0M of it (191 entries) within 30.** The Supreme Court held on 2026-02-20 that IEEPA does not authorize tariffs, and CBP stopped collecting these duties for goods entered on or after 2026-02-24. Recovery depends on where each entry sits in its liquidation cycle:

| Route | Entries | IEEPA duty | When it applies | Deadline |
|---|---:|---:|---|---|
| Claim in CAPE | 522 | $8.4M | unliquidated, or liquidated within 80 days | 80 days after liquidation; none yet while unliquidated |
| File protest | 261 | $4.5M | liquidated 81 to 180 days ago | 180 days after liquidation; earliest 2026-11-25 |
| File at CIT | 585 | $11.9M | past 180 days, or protested and past 80 days | 2 years from deposit; earliest 2027-02-04 |
| Review filing first | 57 | $117K | IEEPA duty line on an entry dated outside the IEEPA dates | correct by post summary correction or protest |

Three further findings:

- **Missed USMCA claims: $538K of base duty overpaid.** 918 lines of Canadian and Mexican parts that Northbridge's own records treat as USMCA-originating were filed without the "S" claim (utilization 88.0%). $128K is still inside the one-year post-importation claim window. The same lines also carried $1.8M of IEEPA duty, which is already counted in the refund figures above.
- **Drawback: screened, not yet sized.** Re-exports of parts to Canada and Mexico match imports of the same 8-digit HTS within the five-year substitution window, but exporting substituted merchandise to a USMCA country does not count as an exportation for substitution drawback (19 U.S.C. 1313(j)(4)(A)). The screen's earlier dollar estimate is therefore withdrawn until exports outside USMCA and direct identification claims are modeled. IEEPA duty ($1.4M on the matched imports) stays out of any drawback base: it is recovered through the refund paths and, for the fentanyl duties, was barred from drawback by the executive orders.
- **Held up by filing errors: 317 refund-eligible entries ($5.2M of IEEPA duty) carry an exception that should be cleared before filing.** Across all entries: 271 lines with a declared origin that differs from the part master, 96 lines classified differently from the approved HTS, 219 entered values that differ from the invoice by more than 2 percent, 122 duplicate lines, 178 missing manufacturer IDs, 101 IEEPA lines applied outside their effective window and 59 lines where an IEEPA line should have been reported but was not.

## 2. Recommended actions

1. **This week: file CAPE Declarations for the 522 CAPE entries, in action-list order.** The list ranks by deadline first, then by refund size, so the entries closest to the 80-day cutoff go first. CBP rejects liquidated entries more than 80 days past liquidation, and liquidation continues weekly; an entry that misses the cutoff is not lost, but it moves to the slower protest or CIT route. Confirm ACH refund enrollment in ACE. For the protested entries still inside 80 days, withdraw the IEEPA-only protest first, because CAPE rejects entries with an open protest.
2. **Within 30 days: decide on CIT litigation.** 585 entries ($11.9M) are outside CAPE. Today only importers with their own CIT action can reach these through CAPE Phase 3. Filing a 28 U.S.C. 1581(i) action before the earliest two-year deadline (2027-02-04, measured conservatively from the deposit date) preserves the claim.
3. **Before each deadline: file protective protests** for the 261 entries in the 81 to 180 day window. The CIT has said IEEPA collection is not a protestable decision, so the protest is a low-cost hedge, not the main route; pair it with the litigation decision.
4. **Within 60 days: file post-importation USMCA claims** for missed lines still inside the one-year window ($128K), and fix the broker's SPI defaulting so new entries carry the claim.
5. **Next quarter: scope a drawback program** on exports outside Canada and Mexico and on direct identification claims, starting with the highest-duty part families, and clean the origin and classification exceptions in the part master, since both affect the refund and drawback figures.

## 3. Method and limitations

- **Data.** Entry summary header, line and tariff (one row per HTS number) data, the ERP part master, invoices and exports. All synthetic for this exercise, shaped like ACE extracts.
- **Isolating IEEPA duty.** Each Chapter 99 number is matched to a reference table of every IEEPA heading (9903.01 and 9903.02), each checked against the live HTS, with effective dates and rates from Federal Register notices and CBP CSMS messages.
- **Routing.** Rules in a configuration file, each with its source: CAPE Phase 1 for unliquidated entries and entries liquidated within 80 days; protest within 180 days of liquidation (19 U.S.C. 1514); CIT action within two years (28 U.S.C. 2636(i)). Days remaining are counted from 2026-11-22.
- **Limitations.** The CIT accrual date is unsettled; the deposit date is the conservative choice. CAPE Phase 3 is sourced from practitioner alerts citing CBP court filings, not a CBP notice. Refund interest (19 U.S.C. 1505(c)) is paid on CAPE refunds but not estimated here. Section 232 duties and IEEPA product carve-outs are not modeled, and the drawback screen assumes each export is unused merchandise matched at the 8-digit level, which needs documentary support.
- **Rules date.** Refund routes reflect the rules as of 2026-11-22, and the rules have changed since. After certifying a class of IEEPA importers on 2026-10-08, the Court of International Trade on 2026-12-18 ordered CBP to reliquidate class members' entries liquidated more than 80 days ago once a CAPE declaration is accepted (Freestyle World, Slip Op. 26-156). CBP has 60 days to program CAPE and 30 more to announce it is ready, and the government reserved its appeal rights. The File protest and File at CIT routes predate that order and are not yet updated for it.
