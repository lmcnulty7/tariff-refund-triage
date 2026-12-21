# Memorandum

**To:** Director of Trade Compliance, Northbridge Auto Components LLC (fictional importer)
**Re:** Recovering IEEPA duties and related findings, entries 2024-01 to 2026-12-18
**Date:** 2026-12-20

> Illustrative memo built on **synthetic data** for a portfolio project. Northbridge Auto Components is fictional. Regulatory facts are sourced in SOURCES.md. Not legal advice.

## 1. Findings and dollar impact

**Northbridge paid $24.9M in IEEPA duties on 1,425 entries, and all of it is recoverable on paper; $4.7M has a filing deadline within 90 days, $1.7M of it (114 entries) within 30.** The Supreme Court held on 2026-02-20 that IEEPA does not authorize tariffs, and CBP stopped collecting these duties for goods entered on or after 2026-02-24. Recovery depends on where each entry sits in its liquidation cycle:

| Route | Entries | IEEPA duty | When it applies | Deadline |
|---|---:|---:|---|---|
| Claim in CAPE | 429 | $6.9M | unliquidated, or liquidated within 80 days | 80 days after liquidation; none yet while unliquidated |
| Wait for CAPE class phase | 939 | $17.9M | liquidated more than 80 days ago; Northbridge has no court case, so it is a class member under the order of 2026-12-18 | none yet: CBP must first give notice that CAPE accepts class members (due within about 90 days of the order) |
| Review filing first | 57 | $117K | IEEPA duty line on an entry dated outside the IEEPA dates | correct by post summary correction or protest |

Three further findings:

- **Missed USMCA claims: $635K of base duty overpaid.** 1,082 lines of Canadian and Mexican parts that Northbridge's own records treat as USMCA-originating were filed without the "S" claim (utilization 88.1%). $218K is still inside the one-year post-importation claim window. The same lines also carried $1.8M of IEEPA duty, which is already counted in the refund figures above. Since February 2026 a missed claim costs more than the base duty: these lines paid $769K under the Section 232 auto parts tariff (25%, where USMCA-eligible parts pay nothing), the Section 122 surcharge and the forced-labor Section 301 duty, none of which applies to goods entered free under USMCA. Whether a post-importation claim also returns those duties is not settled, so the figure is shown for scale and not counted as recoverable.
- **Drawback: about $1.2M available.** Re-exports of parts to countries outside USMCA match imports of the same 8-digit HTS within the five-year substitution window. The 1,201 shipments re-exported to Canada and Mexico are left out: exporting substituted merchandise to a USMCA country does not count as an exportation for substitution drawback (19 U.S.C. 1313(j)(4)(A)); with them the figure would have read $3.0M. The estimate excludes IEEPA duty ($519K on the designated imports), which is recovered through the refund paths and, for the fentanyl duties, was barred from drawback by the executive orders.
- **Corrections still open: $668K to recover and $741K owed, on 1,412 lines.** 375 lines can be fixed by post summary correction, and 63 lines have a last filing day within 30 days. Missed USMCA claims still inside the one-year period ($218K) go by a 19 U.S.C. 1520(d) claim, not a PSC. $359K is underpaid on entries that can no longer take a PSC, where the route is a prior disclosure. $694K of overpayments can no longer be recovered. None of this includes IEEPA duty.
- **Held up by filing errors: 317 refund-eligible entries ($5.2M of IEEPA duty) carry an exception that should be cleared before filing.** Across all entries: 324 lines with a declared origin that differs from the part master, 108 lines classified differently from the approved HTS, 259 entered values that differ from the invoice by more than 2 percent, 144 duplicate lines, 221 missing manufacturer IDs, 101 IEEPA lines applied outside their effective window and 59 lines where an IEEPA line should have been reported but was not.

## 2. Recommended actions

1. **This week: file CAPE Declarations for the 429 CAPE entries, in action-list order.** The list ranks by deadline first, then by refund size, so the entries closest to the 80-day cutoff go first. CBP rejects liquidated entries more than 80 days past liquidation, and liquidation continues weekly; an entry that misses the cutoff is not lost, but it moves to the slower protest or CIT route. Confirm ACH refund enrollment in ACE. For the protested entries still inside 80 days, withdraw the IEEPA-only protest first, because CAPE rejects entries with an open protest.
2. **Now: get ready for the CAPE class phase.** 939 entries ($17.9M) were liquidated more than 80 days ago. Until 2026-12-18 these needed a lawsuit; the Court of International Trade has now ordered CBP to reliquidate class members' entries once a CAPE declaration is accepted, and Northbridge is a class member because it has no case of its own. No lawsuit is needed. Build the declaration file and confirm ACH enrollment so it can be filed the day CBP opens the phase.
3. **Keep the fallback dates on the calendar.** The government reserved its right to appeal the order. Each of these entries keeps the route it had before the order (a protest within 180 days of liquidation, or a 28 U.S.C. 1581(i) action within two years of deposit) and that deadline; if the order is stayed, those dates apply again.
4. **Every week: send each broker its PSC request sheet.** The sheet lists entry, line, field, value filed, corrected value, duty change and last day, soonest first. File PSCs before any CAPE declaration on the same entry: CBP asks for that order, and an accepted declaration sets the entry to liquidate in 45 days. For underpayments past the PSC window, decide on a prior disclosure with your adviser.
5. **Within 60 days: file post-importation USMCA claims** for missed lines still inside the one-year window ($218K), and fix the broker's SPI defaulting so new entries carry the claim.
6. **Next quarter: scope a drawback program** on exports outside Canada and Mexico, starting with the highest-duty part families, and test whether direct identification claims can recover duty on the Canada and Mexico shipments, and clean the origin and classification exceptions in the part master, since both affect the refund and drawback figures.

## 3. Method and limitations

- **Data.** Entry summary header, line and tariff (one row per HTS number) data, the ERP part master, invoices and exports. All synthetic for this exercise, shaped like ACE extracts.
- **Isolating IEEPA duty.** Each Chapter 99 number is matched to a reference table of every IEEPA heading (9903.01 and 9903.02), each checked against the live HTS, with effective dates and rates from Federal Register notices and CBP CSMS messages.
- **Routing.** Rules in a configuration file, each with its source: CAPE Phase 1 for unliquidated entries and entries liquidated within 80 days; the class phase for older entries (CIT Slip Op. 26-156, 2026-12-18); as fallback, protest within 180 days of liquidation (19 U.S.C. 1514) and CIT action within two years (28 U.S.C. 2636(i)). Days remaining are counted from 2026-12-20.
- **Limitations.** The class phase is ordered but not yet open, and the order can be appealed. For the fallback court deadline the accrual date is unsettled; the deposit date is the conservative choice. Refund interest (19 U.S.C. 1505(c)) is paid on CAPE refunds but not estimated here. Section 232 duties and IEEPA product carve-outs are not modeled, and the drawback screen assumes each export is unused merchandise matched at the 8-digit level, which needs documentary support.
- **Rules date.** Refund routes reflect the rules as of 2026-12-20, including the Court of International Trade's class relief order of 2026-12-18 (Freestyle World, Slip Op. 26-156). Importers without their own court case no longer need to sue for entries liquidated more than 80 days ago: CBP must reliquidate them once it opens CAPE Phase 3 to class members, which the order requires within about 90 days. The government reserved its appeal rights, so the earlier protest and court deadlines are kept on each entry as a fallback.
