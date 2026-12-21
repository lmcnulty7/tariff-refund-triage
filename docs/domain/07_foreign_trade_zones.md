# Foreign-trade zones (FTZs)

## Key facts

- **What a zone is.** A site licensed by the FTZ Board where foreign and domestic goods can be stored, manipulated, manufactured and re-exported before formal customs entry [1][2]. Goods in a zone are outside the customs territory for formal entry purposes only; they are still within U.S. jurisdiction [2]. Production activity with foreign components needs advance FTZ Board authorization [2]. The FTZ Act is codified in 19 U.S.C. chapter 1A (81c governs what may be done in a zone) [1]; CBP's rules are 19 CFR Part 146 [3].
- **Why companies use them** [2]: no duty on re-exports; duty deferred until goods leave the zone for U.S. consumption; possible **inverted tariff** savings (pay the finished product's lower rate instead of the components' rates, with Board approval); no duty on waste and scrap; and **weekly entry**, which can cut MPF to one fee per week.
- **Zone status determines the duty.**
  - **Privileged foreign (PF):** requested on CBP Form 214 before any manipulation that changes classification. Duty is fixed at the classification and rate in force on the date the PF application is filed, regardless of later processing [3][4]. PF status cannot be abandoned [3].
  - **Non-privileged foreign (NPF):** classified in its condition when constructively transferred to the customs territory, i.e. when the entry or entry summary is filed [4][5]. This is how inverted tariff benefits arise.
- **Entry types.** Admission into a zone is entry type 26; withdrawal for consumption is type **06** (FTZ consumption) [6]. Type 06 entry summaries are due within 10 working days after release [7].
- **Weekly entry.** When goods are made or changed in the zone within 24 hours before transfer, the port director may allow one entry for a calendar week's estimated removals [8].
- **IEEPA forced PF status.** Goods subject to the fentanyl duties admitted on or after 2025-02-04 had to be admitted in PF status (EO 14193 sec. 2(f) for Canada; EO 14195 sec. 2(e) for China) [9][10]. For reciprocal duties the same applied to admissions on or after 2025-04-09 (EO 14257 sec. 3(g)) [11]. Goods eligible for domestic status were excluded [9][10][11]. On entry for consumption such goods pay the IEEPA duty and the rate in effect at admission [12].
- **Rate date.** For type 06 entries of PF merchandise, ACE takes the rate date from the privileged FTZ merchandise filing date, not the entry date [12].
- **Consequence for refunds.** Because PF duty is locked at admission, a type 06 entry filed after IEEPA collection ended (2026-02-24) could still carry IEEPA duty for goods admitted earlier (inference from [11][12]; confirm against CBP guidance before relying on it).

## How it shows up in the data

- `entry_header.entry_type = '06'`, plus (if modeled) a zone ID, admission date and zone status per line (privileged foreign, non-privileged foreign, and others defined in Part 146) [3][5].
- For PF lines, the IEEPA eligibility test must use the admission or PF filing date, not `entry_date`.
- Weekly entries cover many removals, so line counts per entry are higher and the MPF cap is hit more often.

## Common data quality issues

- Type 06 lines evaluated on entry date instead of PF filing date [12].
- IEEPA-subject goods shown in NPF status after the PF mandate dates [9][11].
- Missing admission dates, which blocks rate-date logic.
- Weekly entries whose actual removals exceed the estimate without a supplemental entry [8].
- FTZ origin or classification differing from the admission record (PF classification is binding) [3].

## Sources

1. 19 U.S.C. 81c, https://www.law.cornell.edu/uscode/text/19/81c
2. International Trade Administration, U.S. Foreign-Trade Zones: About FTZs, https://www.trade.gov/about-ftzs
3. 19 CFR 146.41, https://www.ecfr.gov/current/title-19/section-146.41
4. 19 CFR 146.65, https://www.ecfr.gov/current/title-19/section-146.65
5. 19 CFR 146.42, https://www.ecfr.gov/current/title-19/section-146.42
6. CBP Form 7501 Instructions (rev. 11/26), Block 2, https://www.cbp.gov/sites/default/files/2026-11/cbp_form_7501.pdf
7. CBP ACE Entry Summary Business Process Document v12.0, FTZ section, https://www.cbp.gov/sites/default/files/assets/documents/2023-Dec/CBP%20Publication%20No.%203499-1223%20-%20ACE%20ESBP%20Document%20External%20Version%2012.0.pdf
8. 19 CFR 146.63, https://www.ecfr.gov/current/title-19/section-146.63
9. Executive Order 14193, 90 FR 9113 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02406.htm
10. Executive Order 14195, 90 FR 9121 (2025-02-07), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02408.htm
11. Executive Order 14257, 90 FR 15041 (2025-04-07), https://www.govinfo.gov/content/pkg/FR-2025-04-07/html/2025-06063.htm
12. CBP, IEEPA Frequently Asked Questions, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-faq
