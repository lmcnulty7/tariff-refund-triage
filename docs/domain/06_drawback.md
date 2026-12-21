# Duty drawback (TFTEA)

## Key facts

- **What it is.** A refund of duties, taxes and fees paid on imports when the goods, or goods made from them, are exported or destroyed under CBP supervision [1].
- **Main types** [1]:
  - **Manufacturing direct identification, 1313(a):** exported articles made in the U.S. with the imported merchandise.
  - **Manufacturing substitution, 1313(b):** the imported merchandise, or merchandise in the **same 8-digit HTS subheading**, is used in manufacture within 5 years of importation.
  - **Unused direct identification, 1313(j)(1):** the imported goods themselves are exported or destroyed unused within 5 years of importation and before the claim is filed.
  - **Unused substitution, 1313(j)(2):** other merchandise (imported or domestic) in the **same 8-digit HTS subheading** is exported or destroyed unused within **5 years** of the import and before the claim is filed. TFTEA changed this window from 3 to 5 years and replaced "commercially interchangeable" with the 8-digit test [1].
- **The "other" rule.** If the 8-digit article description begins with "other", substitution must match at the 10-digit level, and the 10-digit description must not begin with "other" [1].
- **Amount.** 99% of the duties, taxes and fees paid. For substitution, 99% of the lesser of the duties paid on the import or the duties that would apply to the exported article if it were imported [1][2]. Substitution unused claims use per-unit averaging [2].
- **USMCA destinations.** Exporting merchandise that is substituted for the imported merchandise to a USMCA country (Canada or Mexico) does not count as an exportation for unused substitution drawback, 1313(j)(4)(A) [1]. This project's substitution screen therefore counts only exports to other countries and reports beside it what the figure would be if every export counted (DECISIONS.md D080).
- **Filing window.** A drawback claim must be filed within **5 years of the date of importation**; incomplete claims are abandoned [1][3]. Claims are filed electronically in ACE [4]. TFTEA claims were accepted from 2018-02-24, and the final rule took effect 2018-12-17 [5]. ACE treats drawback as entry type 47 [6].
- **Payment timing.** Refunds require the import entries to be liquidated and past the 180-day protest period, with no open protests [3].
- **Trade remedy duties.** Section 301 duties are eligible for drawback; Section 232 duties are not [3]. Both the Chapter 99 and the Chapter 1 to 97 numbers must be reported on the claim, and for substitution claims the unit of measure must match the 7501 [3].
- **IEEPA duties.**
  - Fentanyl duties on Canada, Mexico and China: "No drawback shall be available with respect to the duties imposed pursuant to this order" (EO 14193 sec. 2(g), EO 14194 sec. 2(f), EO 14195 sec. 2(f)) [7][8][9].
  - Reciprocal duties: CBP stated "Drawback is available with respect to the additional duties imposed pursuant to this Executive Order" (CSMS #64680374) [10].
  - Interaction with refunds: CAPE Phase 1 excludes entries designated on a drawback claim, and CBP encourages placing drawback-eligible entries on a CAPE declaration before filing drawback [6]. Treat drawback on reciprocal duties as superseded by the CAPE refund where both apply (inference, confidence medium).
- **Proof of export** must show date of export, exporter, description, quantity and unit, Schedule B or HTS number, and destination; acceptable evidence includes carrier documents and records from a U.S. government electronic export system (AES) [11].

## How it shows up in the data

- Imports: `entry_line` (HTS 8-digit = `left(hts10, 8)`, quantity, unit, entry date) joined to `entry_tariff` for duty per unit by program.
- Exports: `exports` (export date, Schedule B or HTS, quantity, unit, destination, ITN).
- Matching for unused substitution: same 8-digit HTS (10-digit when the 8-digit description starts with "other"), export date within 5 years after import date, claim date within 5 years of import, quantity consumed first-in first-out. Exclude Section 232 and IEEPA fentanyl duty from the refundable base.

## Common data quality issues

- Export dated before the matched import, or more than 5 years after it.
- Units of measure that differ between import and export records [3].
- Schedule B codes that do not map to the import's 8-digit HTS.
- The same import quantity claimed twice across claims.
- Refund estimates that include Section 232 or IEEPA fentanyl duty [3][7].
- Exports with no ITN or carrier evidence [11].

## Sources

1. 19 U.S.C. 1313, https://www.law.cornell.edu/uscode/text/19/1313
2. 19 CFR 190.32, https://www.ecfr.gov/current/title-19/section-190.32
3. CBP, Drawback: Trade Remedies FAQs, https://www.cbp.gov/trade/automated/news/drawback/drawback-trade-remedies-frequently-asked-questions
4. 19 CFR 190.51, https://www.ecfr.gov/current/title-19/section-190.51
5. CBP, Modernized Drawback final rule, 83 FR (2018-12-18), https://www.govinfo.gov/content/pkg/FR-2018-12-18/html/2018-26793.htm
6. CBP, IEEPA Duty Refunds, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-duty-refunds
7. Executive Order 14193, 90 FR 9113 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02406.htm
8. Executive Order 14194, 90 FR 9117 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02407.htm
9. Executive Order 14195, 90 FR 9121 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02408.htm
10. CBP CSMS #64680374, Guidance: Reciprocal Tariffs (2025-04-08), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3daf1b6
11. 19 CFR 190.72, https://www.ecfr.gov/current/title-19/section-190.72
