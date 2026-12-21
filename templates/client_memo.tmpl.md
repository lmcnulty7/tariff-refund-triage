# Memorandum

**To:** Director of Trade Compliance, Northbridge Auto Components LLC (fictional importer)
**Re:** Recovering IEEPA duties and related findings, entries January 2024 to June 2026
**Date:** {{as_of}}

> Illustrative memo built on **synthetic data** for a portfolio project. Northbridge Auto Components is fictional. Regulatory facts are sourced in SOURCES.md. Not legal advice.

## 1. Findings and dollar impact

**Northbridge paid {{impa_ieepa}} in IEEPA duties on {{impa_entries}} entries, and all of it is recoverable on paper; {{impa_due90_duty}} has a filing deadline within 90 days, {{impa_due30_duty}} of it ({{impa_due30_entries}} entries) within 30.** The Supreme Court held on 2026-02-20 that IEEPA does not authorize tariffs, and CBP stopped collecting these duties for goods entered on or after 2026-02-24. Recovery depends on where each entry sits in its liquidation cycle:

| Route | Entries | IEEPA duty | When it applies | Deadline |
|---|---:|---:|---|---|
| Claim in CAPE | {{impa_cape_entries}} | {{impa_cape_duty}} | unliquidated, or liquidated within 80 days | 80 days after liquidation; none yet while unliquidated |
| File protest | {{impa_protest_entries}} | {{impa_protest_duty}} | liquidated 81 to 180 days ago | 180 days after liquidation; earliest {{impa_protest_earliest}} |
| File at CIT | {{impa_cit_entries}} | {{impa_cit_duty}} | past 180 days, or protested and past 80 days | 2 years from deposit; earliest {{impa_cit_earliest}} |
| Review filing first | {{impa_review_entries}} | {{impa_review_duty}} | IEEPA duty line on an entry dated outside the IEEPA dates | correct by post summary correction or protest |

Three further findings:

- **Missed USMCA claims: {{impa_fta_overpaid}} of base duty overpaid.** {{impa_fta_missed_lines}} lines of Canadian and Mexican parts that Northbridge's own records treat as USMCA-originating were filed without the "S" claim (utilization {{impa_fta_util}}). {{impa_fta_recoverable}} is still inside the one-year post-importation claim window. The same lines also carried {{impa_fta_ieepa}} of IEEPA duty, which is already counted in the refund figures above.
- **Drawback: screened, not yet sized.** Re-exports of parts to Canada and Mexico match imports of the same 8-digit HTS within the five-year substitution window, but exporting substituted merchandise to a USMCA country does not count as an exportation for substitution drawback (19 U.S.C. 1313(j)(4)(A)). The screen's earlier dollar estimate is therefore withdrawn until exports outside USMCA and direct identification claims are modeled. IEEPA duty ({{impa_drawback_ieepa_excluded}} on the matched imports) stays out of any drawback base: it is recovered through the refund paths and, for the fentanyl duties, was barred from drawback by the executive orders.
- **Held up by filing errors: {{impa_dq_entries}} refund-eligible entries ({{impa_dq_duty}} of IEEPA duty) carry an exception that should be cleared before filing.** Across all entries: {{impa_v03_count}} lines with a declared origin that differs from the part master, {{impa_v01_count}} lines classified differently from the approved HTS, {{impa_v05_count}} entered values that differ from the invoice by more than 2 percent, {{impa_v04_count}} duplicate lines, {{impa_v02_count}} missing manufacturer IDs, {{impa_v07_count}} IEEPA lines applied outside their effective window and {{impa_v06_count}} lines where an IEEPA line should have been reported but was not.

## 2. Recommended actions

1. **This week: file CAPE Declarations for the {{impa_cape_entries}} CAPE entries, in action-list order.** The list ranks by deadline first, then by refund size, so the entries closest to the 80-day cutoff go first. CBP rejects liquidated entries more than 80 days past liquidation, and liquidation continues weekly; an entry that misses the cutoff is not lost, but it moves to the slower protest or CIT route. Confirm ACH refund enrollment in ACE. For the protested entries still inside 80 days, withdraw the IEEPA-only protest first, because CAPE rejects entries with an open protest.
2. **Within 30 days: decide on CIT litigation.** {{impa_cit_entries}} entries ({{impa_cit_duty}}) are outside CAPE. Today only importers with their own CIT action can reach these through CAPE Phase 3. Filing a 28 U.S.C. 1581(i) action before the earliest two-year deadline ({{impa_cit_earliest}}, measured conservatively from the deposit date) preserves the claim.
3. **Before each deadline: file protective protests** for the {{impa_protest_entries}} entries in the 81 to 180 day window. The CIT has said IEEPA collection is not a protestable decision, so the protest is a low-cost hedge, not the main route; pair it with the litigation decision.
4. **Within 60 days: file post-importation USMCA claims** for missed lines still inside the one-year window ({{impa_fta_recoverable}}), and fix the broker's SPI defaulting so new entries carry the claim.
5. **Next quarter: scope a drawback program** on exports outside Canada and Mexico and on direct identification claims, starting with the highest-duty part families, and clean the origin and classification exceptions in the part master, since both affect the refund and drawback figures.

## 3. Method and limitations

- **Data.** Entry summary header, line and tariff (one row per HTS number) data, the ERP part master, invoices and exports. All synthetic for this exercise, shaped like ACE extracts.
- **Isolating IEEPA duty.** Each Chapter 99 number is matched to a reference table of every IEEPA heading (9903.01 and 9903.02), each checked against the live HTS, with effective dates and rates from Federal Register notices and CBP CSMS messages.
- **Routing.** Rules in a configuration file, each with its source: CAPE Phase 1 for unliquidated entries and entries liquidated within 80 days; protest within 180 days of liquidation (19 U.S.C. 1514); CIT action within two years (28 U.S.C. 2636(i)). Days remaining are counted from {{as_of}}.
- **Limitations.** The CIT accrual date is unsettled; the deposit date is the conservative choice. CAPE Phase 3 is sourced from practitioner alerts citing CBP court filings, not a CBP notice. Refund interest (19 U.S.C. 1505(c)) is paid on CAPE refunds but not estimated here. Section 232 duties and IEEPA product carve-outs are not modeled, and the drawback screen assumes each export is unused merchandise matched at the 8-digit level, which needs documentary support.
- **Rules date.** {{rules_as_of_note}}
