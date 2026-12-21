# Memorandum

**To:** Director of Trade Compliance, Northbridge Auto Components LLC (fictional importer)
**Re:** Recovering IEEPA duties and related findings, entries {{data_start}} to {{data_end}}
**Date:** {{as_of}}

> Illustrative memo built on **synthetic data** for a portfolio project. Northbridge Auto Components is fictional. Regulatory facts are sourced in SOURCES.md. Not legal advice.

## 1. Findings and dollar impact

**Northbridge paid {{impa_ieepa}} in IEEPA duties on {{impa_entries}} entries, and all of it is recoverable on paper; {{impa_due90_duty}} has a filing deadline within 90 days, {{impa_due30_duty}} of it ({{impa_due30_entries}} entries) within 30.** The Supreme Court held on 2026-02-20 that IEEPA does not authorize tariffs, and CBP stopped collecting these duties for goods entered on or after 2026-02-24. Recovery depends on where each entry sits in its liquidation cycle:

| Route | Entries | IEEPA duty | When it applies | Deadline |
|---|---:|---:|---|---|
| Claim in CAPE | {{impa_cape_entries}} | {{impa_cape_duty}} | unliquidated, or liquidated within 80 days | 80 days after liquidation; none yet while unliquidated |
| Wait for CAPE class phase | {{impa_class_entries}} | {{impa_class_duty}} | liquidated more than 80 days ago; Northbridge has no court case, so it is a class member under the order of 2026-12-18 | none yet: CBP must first give notice that CAPE accepts class members (due within about 90 days of the order) |
| Review filing first | {{impa_review_entries}} | {{impa_review_duty}} | IEEPA duty line on an entry dated outside the IEEPA dates | correct by post summary correction or protest |

Three further findings:

- **Missed USMCA claims: {{impa_fta_overpaid}} of base duty overpaid.** {{impa_fta_missed_lines}} lines of Canadian and Mexican parts that Northbridge's own records treat as USMCA-originating were filed without the "S" claim (utilization {{impa_fta_util}}). {{impa_fta_recoverable}} is still inside the one-year post-importation claim window. The same lines also carried {{impa_fta_ieepa}} of IEEPA duty, which is already counted in the refund figures above. Since February 2026 a missed claim costs more than the base duty: these lines paid {{impa_fta_stack_avoidable}} under the Section 232 auto parts tariff (25%, where USMCA-eligible parts pay nothing), the Section 122 surcharge and the forced-labor Section 301 duty, none of which applies to goods entered free under USMCA. Whether a post-importation claim also returns those duties is not settled, so the figure is shown for scale and not counted as recoverable.
- **Drawback: about {{impa_drawback}} available.** Re-exports of parts to countries outside USMCA match imports of the same 8-digit HTS within the five-year substitution window. The {{impa_drawback_usmca_exports}} shipments re-exported to Canada and Mexico are left out: exporting substituted merchandise to a USMCA country does not count as an exportation for substitution drawback (19 U.S.C. 1313(j)(4)(A)); with them the figure would have read {{impa_drawback_all_exports}}. The estimate excludes IEEPA duty ({{impa_drawback_ieepa_excluded}} on the designated imports), which is recovered through the refund paths and, for the fentanyl duties, was barred from drawback by the executive orders.
- **Held up by filing errors: {{impa_dq_entries}} refund-eligible entries ({{impa_dq_duty}} of IEEPA duty) carry an exception that should be cleared before filing.** Across all entries: {{impa_v03_count}} lines with a declared origin that differs from the part master, {{impa_v01_count}} lines classified differently from the approved HTS, {{impa_v05_count}} entered values that differ from the invoice by more than 2 percent, {{impa_v04_count}} duplicate lines, {{impa_v02_count}} missing manufacturer IDs, {{impa_v07_count}} IEEPA lines applied outside their effective window and {{impa_v06_count}} lines where an IEEPA line should have been reported but was not.

## 2. Recommended actions

1. **This week: file CAPE Declarations for the {{impa_cape_entries}} CAPE entries, in action-list order.** The list ranks by deadline first, then by refund size, so the entries closest to the 80-day cutoff go first. CBP rejects liquidated entries more than 80 days past liquidation, and liquidation continues weekly; an entry that misses the cutoff is not lost, but it moves to the slower protest or CIT route. Confirm ACH refund enrollment in ACE. For the protested entries still inside 80 days, withdraw the IEEPA-only protest first, because CAPE rejects entries with an open protest.
2. **Now: get ready for the CAPE class phase.** {{impa_class_entries}} entries ({{impa_class_duty}}) were liquidated more than 80 days ago. Until 2026-12-18 these needed a lawsuit; the Court of International Trade has now ordered CBP to reliquidate class members' entries once a CAPE declaration is accepted, and Northbridge is a class member because it has no case of its own. No lawsuit is needed. Build the declaration file and confirm ACH enrollment so it can be filed the day CBP opens the phase.
3. **Keep the fallback dates on the calendar.** The government reserved its right to appeal the order. Each of these entries keeps the route it had before the order (a protest within 180 days of liquidation, or a 28 U.S.C. 1581(i) action within two years of deposit) and that deadline; if the order is stayed, those dates apply again.
4. **Within 60 days: file post-importation USMCA claims** for missed lines still inside the one-year window ({{impa_fta_recoverable}}), and fix the broker's SPI defaulting so new entries carry the claim.
5. **Next quarter: scope a drawback program** on exports outside Canada and Mexico, starting with the highest-duty part families, and test whether direct identification claims can recover duty on the Canada and Mexico shipments, and clean the origin and classification exceptions in the part master, since both affect the refund and drawback figures.

## 3. Method and limitations

- **Data.** Entry summary header, line and tariff (one row per HTS number) data, the ERP part master, invoices and exports. All synthetic for this exercise, shaped like ACE extracts.
- **Isolating IEEPA duty.** Each Chapter 99 number is matched to a reference table of every IEEPA heading (9903.01 and 9903.02), each checked against the live HTS, with effective dates and rates from Federal Register notices and CBP CSMS messages.
- **Routing.** Rules in a configuration file, each with its source: CAPE Phase 1 for unliquidated entries and entries liquidated within 80 days; the class phase for older entries (CIT Slip Op. 26-156, 2026-12-18); as fallback, protest within 180 days of liquidation (19 U.S.C. 1514) and CIT action within two years (28 U.S.C. 2636(i)). Days remaining are counted from {{as_of}}.
- **Limitations.** The class phase is ordered but not yet open, and the order can be appealed. For the fallback court deadline the accrual date is unsettled; the deposit date is the conservative choice. Refund interest (19 U.S.C. 1505(c)) is paid on CAPE refunds but not estimated here. Section 232 duties and IEEPA product carve-outs are not modeled, and the drawback screen assumes each export is unused merchandise matched at the 8-digit level, which needs documentary support.
- **Rules date.** {{rules_as_of_note}}
