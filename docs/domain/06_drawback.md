# Duty drawback (TFTEA)

All entry and export data in this project is synthetic. The rules below are real; those used by the workbench were re-read on 2026-12-20 (copies in `data/raw/drawback/`) and live in `config/drawback_rules.yaml`.

## Key facts

- **What it is.** A refund of duties, taxes and fees paid on imports when the goods, or goods made from them, are exported or destroyed under CBP supervision [1].
- **Two questions, kept apart.** The *provision* says why the refund is due: manufacturing (1313(a), (b)), rejected merchandise (1313(c)), unused merchandise (1313(j)), and others. The *method* says how the import is tied to the export: direct identification (the same goods) or substitution (other goods standing in). Substitution is a method inside a provision, not a third claim type [1].
- **Unused merchandise, direct identification, 1313(j)(1).** The imported goods themselves are exported or destroyed, unused, before the close of the 5-year period beginning on the date of importation and before the claim is filed [1][14]. Refund: not more than 99% of the duties paid on those goods, taken as the duty paid for the unit or the duty attributable to it under an approved accounting method [4][14].
- **Unused merchandise, substitution, 1313(j)(2).** Other merchandise (imported or domestic) in the **same 8-digit HTS subheading** is exported or destroyed, unused, inside the same 5 years, while in the claimant's possession [1]. TFTEA changed the window from 3 to 5 years and replaced "commercially interchangeable" with the 8-digit test [1].
- **The "other" rule.** If the 8-digit article description begins with "other", substitution must match at the 10-digit level, and the 10-digit description must not begin with "other" [1].
- **The lesser-of limit (substitution only).** Not more than 99% of the lesser of (i) the duties paid on the imported merchandise and (ii) the duties that would apply to the exported article if it were imported [1][2]. The eligible amount is found by **per unit averaging**: the line's duty spread equally over every unit on the entry summary line [2][12]. The regulation does not say which rate and value give amount (ii). CBP's FAQ calls it the lesser of value rule: the amount "will be limited by the value of the substituted merchandise when it is lower than the value of the imported merchandise" [3]. This project applies the import line's duty rate to the export's unit value (confidence medium).
- **One method per entry line.** A single entry summary line may not be split between direct identification and substitution; the first claim accepted sets the method for the rest of the line [4].
- **Identifying fungible goods.** Units that can be specifically identified must be. Fungible lots in one inventory may be identified by an accounting method (first-in first-out, last-in first-out, low-to-high, average), with all receipts and withdrawals recorded and the method used exclusively for at least a year [13]. These are identification methods for direct identification; they are not designation orders for substitution.
- **Canada and Mexico.**
  - Exporting merchandise substituted for the import to a USMCA country "shall not constitute an exportation" for 1313(j)(2) [1]. No substitution claim rests on such an export.
  - USMCA drawback is otherwise limited to the lower of the duties paid in the United States and the duties paid in Canada or Mexico [16].
  - A good exported to Canada or Mexico **in the same condition** as imported is outside that limit: it is not a "good subject to USMCA drawback" [15] and is eligible under 1313(j)(1) "without regard to the limitation" [16]. Testing, cleaning, repacking, sorting, marking and inspecting do not change the condition [15][16].
- **Filing window.** A drawback claim must be filed not later than **5 years after the date of importation**; incomplete claims are abandoned [1][4]. Claims are filed electronically in ACE [4]. TFTEA claims were accepted from 2018-02-24, and the final rule took effect 2018-12-17 [5]. ACE treats drawback as entry type 47 [6].
- **Before the first claim.** Notice of intent to export on CBP Form 7553 at least 5 working days ahead, unless the claimant holds a waiver of prior notice, which works prospectively only [17]. Past exports made without notice may still qualify on a written application, a procedure available once unless good cause is shown [17]. Accelerated payment (estimated drawback paid before the drawback entry liquidates) needs a bond covering the amount [18].
- **Payment timing.** Refunds require the import entries to be liquidated and past the 180-day protest period, with no open protests [3].
- **Trade remedy duties, program by program.** Section 301 duties are eligible [3], including the 2026 forced-labor and Brazil actions; Section 122 duty is eligible; Section 232 is set by each proclamation (auto parts: none; steel, aluminum and copper: manufacturing claims only, under conditions). The rules and their sources are in [10_tariff_stack_2026.md](10_tariff_stack_2026.md) and the `drawback_eligible` flag of each program in `config/tariff_stack.yaml`. CBP's FAQ still says Section 232 duty is never refundable; it was last modified on 2025-03-07, before those proclamations [3]. Both the Chapter 99 and the Chapter 1 to 97 numbers must be reported on the claim, and for substitution claims the unit of measure must match the 7501 [3].
- **IEEPA duties.**
  - Fentanyl duties on Canada, Mexico and China: "No drawback shall be available with respect to the duties imposed pursuant to this order" (EO 14193 sec. 2(g), EO 14194 sec. 2(f), EO 14195 sec. 2(f)) [7][8][9].
  - Reciprocal duties: CBP stated "Drawback is available with respect to the additional duties imposed pursuant to this Executive Order" (CSMS #64680374) [10].
  - Interaction with refunds: CAPE does not accept an entry summary associated with a drawback entry, and CBP asks filers to submit the CAPE declaration before filing a drawback claim [6][19]. This project leaves IEEPA duty out of the drawback base and flags designated entries that still have an IEEPA refund to claim.
- **Proof of export** must show date of export, exporter, description, quantity and unit, Schedule B or HTS number, and destination; acceptable evidence includes carrier documents and records from a U.S. government electronic export system (AES) [11].

## How the workbench decides

| Export shipment | Method | Status | Refund |
|---|---|---|---|
| To Canada or Mexico, lot reference present | Direct identification of that import line | Claimable | 99% of the duty paid on the units |
| To Canada or Mexico, no lot reference | Direct identification by first-in first-out on the same part | Needs inventory records | Sized, not counted |
| To any other country | Substitution on the 8-digit HTS | Claimable | 99% of the lesser of the two amounts, per unit |

An import line used for direct identification is closed to substitution, and no unit is designated twice. Only duty-paid lines are designated.

## How it shows up in the data

- Imports: `fct_entry_line` (HTS, quantity, entered value, duty by program, entry date).
- Exports: `exports` (export date, Schedule B, quantity, unit value, destination, ITN, and `lot_entry_number` with `lot_line_number`: the import line the shipment was picked from, blank on about a quarter of rows).
- `outputs/drawback_matches.csv` is the claim ledger: one row per shipment and import line with `provision`, `method`, `claim_status`, `duty_per_unit`, `exported_article_duty_per_unit`, `recoverable_per_unit`, `limited_by`, the refund by duty program, `claim_deadline_date`, `cape_first` and `open_correction`.
- Also written: `drawback_summary.csv`, `drawback_by_program.csv`, `drawback_bridge.csv`, `drawback_order_comparison.csv`, `drawback_proof_gaps.csv`, `drawback_calendar.csv`, `drawback_unplaced_exports.csv`.

## Worked examples (rows of the ledger, analysis date 2026-12-20)

| Shipment | Import designated | Arithmetic | Result |
|---|---|---|---|
| XB002085, 1,401 units to Australia at $23.93 | HL2-0119618-0 line 1, a different part in the same subheading 8516.79.00, entered at $30.39 a unit with $12.2167 of eligible duty a unit (a 40.2% rate) | Exported article: 40.2% of $23.93 = $9.6199, below $12.2167. 0.99 x 1,401 x 9.6199 | Substitution, $13,342.65; $3,601.74 held back by the limit |
| XB002171, 1,527 units to the United Kingdom at $19.25 | HL2-0117942-6 line 2, entered at $15.25 a unit with $7.2437 of duty a unit | Exported article: 47.5% of $19.25 = $9.1438, above $7.2437, so the import side decides. 0.99 x 1,527 x 7.2437 | Substitution, $10,950.57 |
| XA001793, 1,096 units to Canada, lot NB7-0118753-5 line 5 | The lot itself, $10.7725 of duty a unit | No lesser-of limit. 0.99 x 1,096 x 10.7725 | Direct identification, $11,688.60 |
| XB002392, 3,574 units to Canada, no lot reference | First-in first-out points to HL2-0111738-4 line 2, $3.33 a unit | 0.99 x 3,574 x 3.33 = $11,782.49 | Needs inventory records; not in the claimable total |

## Common data quality issues

- Export dated before the matched import, or more than 5 years after it.
- Units of measure that differ between import and export records [3].
- Schedule B codes that do not map to the import's 8-digit HTS.
- The same import quantity claimed twice across claims, or one entry line used under both methods [4].
- Substitution claimed on an export to Canada or Mexico [1].
- Refund estimates that ignore the lesser-of limit, or that include Section 232 or IEEPA fentanyl duty [2][3][7].
- Exports with no ITN or carrier evidence [11], or with no record tying the shipment to its import lot.

## What is simplified here

- The same part number exported is taken to mean unused and in the same condition as imported.
- Entry date stands in for the date of importation; merchandise processing fee and taxes are left out.
- The data has no domestic sales, so first-in first-out sizing has no other withdrawals to work with.
- Manufacturing and rejected-merchandise drawback, and claims already filed, are not modeled.

## Sources

1. 19 U.S.C. 1313, https://www.law.cornell.edu/uscode/text/19/1313
2. 19 CFR 190.32, https://www.law.cornell.edu/cfr/text/19/190.32
3. CBP, Drawback: Trade Remedies FAQs (last modified 2025-03-07), https://www.cbp.gov/trade/automated/news/drawback/drawback-trade-remedies-frequently-asked-questions
4. 19 CFR 190.51, https://www.law.cornell.edu/cfr/text/19/190.51
5. CBP, Modernized Drawback final rule, 83 FR (2018-12-18), https://www.govinfo.gov/content/pkg/FR-2018-12-18/html/2018-26793.htm
6. CBP, IEEPA Duty Refunds, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-duty-refunds
7. Executive Order 14193, 90 FR 9113 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02406.htm
8. Executive Order 14194, 90 FR 9117 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02407.htm
9. Executive Order 14195, 90 FR 9121 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02408.htm
10. CBP CSMS #64680374, Guidance: Reciprocal Tariffs (2025-04-08), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3daf1b6
11. 19 CFR 190.72, https://www.ecfr.gov/current/title-19/section-190.72
12. 19 CFR 190.2, https://www.law.cornell.edu/cfr/text/19/190.2
13. 19 CFR 190.14, https://www.law.cornell.edu/cfr/text/19/190.14
14. 19 CFR 190.31, https://www.law.cornell.edu/cfr/text/19/190.31
15. 19 U.S.C. 4534, https://www.law.cornell.edu/uscode/text/19/4534
16. 19 CFR 182.44 and 182.45, https://www.law.cornell.edu/cfr/text/19/182.45
17. 19 CFR 190.35, 190.36 and 190.91, https://www.law.cornell.edu/cfr/text/19/190.35
18. 19 CFR 190.92, https://www.law.cornell.edu/cfr/text/19/190.92
19. CBP, CSMS 68340863, CAPE Phase 1, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/412cc7f
