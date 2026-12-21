# Chapter 99: additional duties and stacking

## Key facts

- **What Chapter 99 is.** "Temporary legislation; temporary modifications established pursuant to trade legislation" [1]. Subchapter III holds "the temporary modifications of the provisions in the tariff schedule established pursuant to trade legislation"; unless stated otherwise they last until suspended or terminated [1]. The HS leaves chapters 98 and 99 to each country [2].
- **One line, several HTS numbers.** A Chapter 99 number does not replace the product's classification. It is reported on the same entry summary line, ahead of it, in this order: Chapter 98 (if any); Chapter 99 additional duties (Section 301, then 338, then 232, then 201 duty, then 201 quota); Chapter 99 replacement-duty provisions; other quota; and **the Chapter 1 to 97 number last**. Entered value is reported on the Chapter 1 to 97 number [3].
- **Duty math.** Each duty is "the rate times the dutiable value or quantity", reported directly opposite the rate [4]. Chapter 99 text reads "The duty provided in the applicable subheading + 25%" [5], so an ad valorem Chapter 99 duty = Chapter 99 rate x the line's entered value. In CAPE, a goods value above $0.00 on a Chapter 99 line is an error [6].
- **Program examples (current HTS)** [5][7]:

| Program | Example headings | Rate text |
|---|---|---|
| Section 301 (China) | 9903.88.01, 9903.88.03 | + 25% |
| Section 232 steel derivatives | 9903.81.87 to 9903.81.93 | per proclamation |
| Section 232 aluminum | 9903.85.02, 9903.85.04, 9903.85.07 to .09; 9903.85.67 (Russia) | 9903.85.67: + 200% |
| IEEPA Mexico (fentanyl) | 9903.01.01; USMCA exception 9903.01.04 | + 25% |
| IEEPA Canada (fentanyl) | 9903.01.10; USMCA exception 9903.01.14 | + 35% |
| IEEPA China/Hong Kong (fentanyl) | 9903.01.24 | + 10% |
| IEEPA reciprocal baseline | 9903.01.25 | + 10% |
| IEEPA reciprocal, country-specific | 9903.02.02, 9903.02.03, ... | + 15%, + 30%, ... |

  Older Section 232 steel numbers in 9903.80 were not found in the current release (unverified).
- **Non-stacking (EO 14289, 2025-04-29)** [8]: goods subject to Section 232 autos/parts duties are not also subject to IEEPA Canada/Mexico or 232 steel/aluminum; goods subject to IEEPA Canada/Mexico are not also subject to 232 steel/aluminum; 232 steel and aluminum can both apply. CBP's later hierarchy (updated 2026-02-04) adds semiconductors, medium and heavy-duty vehicles, copper and timber [9].
- **Reciprocal exceptions.** Reciprocal duties are outside EO 14289 but have their own exceptions: products of Canada (9903.01.26) and Mexico (9903.01.27), and goods subject to Section 232 (9903.01.33) [9]. Steel/aluminum/copper content is split onto a separate line so 232 applies to the metal content and reciprocal to the rest [9]. Articles with at least 20% U.S. content are split into U.S. and non-U.S. lines under 9903.01.34 [9].
- **IEEPA China stacks.** The China IEEPA duty applies in addition to all other duties, including Section 301 [9][10].
- **Rate date.** Rates follow the date of entry for consumption or withdrawal from warehouse; for FTZ privileged foreign merchandise, the privileged status filing date [9].
- **End of IEEPA.** Collection stopped for goods entered on or after 12:00 a.m. ET on **2026-02-24**; IEEPA HTS numbers went inactive in ACE (CSMS #67834313) [11].

## How it shows up in the data

`entry_tariff` has one row per HTS number on a line: `tariff_seq`, `hts_number`, `rate_pct` and `duty_amount`, with Chapter 99 numbers first and the base HTS last. Like ACE data it carries no program label, so `staging.stg_entry_tariff` derives `is_chapter99` from the 99 prefix and `is_ieepa` by joining `hts_number` to `data/reference/ieepa_ch99.csv`. The IEEPA duty on a line is the sum of `duty_amount` on IEEPA rows (`marts.fct_entry_line.ieepa_duty`). Validation checks V06 and V07 compare those rows with the entry date, the country of origin and the SPI code.

## Common data quality issues

- Chapter 99 line **missing** on an eligible origin and date, or **present outside** its effective window (e.g. IEEPA on an entry dated 2026-02-24 or later) [11].
- Chapter 99 line on an ineligible origin (Mexico heading on a Chinese-origin line).
- Stacking violations: IEEPA Canada plus 232 steel on the same line [8].
- Entered value posted on the Chapter 99 row instead of the Chapter 1 to 97 row [3][6].
- Duty not equal to rate x value (rounding, wrong base, rate from another date).
- Sequence out of order (base HTS first) [3].

## Sources

1. USITC, HTSUS Chapter 99 (Revision 23, 2026), chapter title and subchapter III U.S. note 1, https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2099
2. CBP, Tariff Classification ICP (May 2004), https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/icp017r2_3_0.pdf
3. CBP, Entry Summary Order of Reporting for Multiple HTS Classifications in ACE, https://www.cbp.gov/trade/programs-administration/entry-summary/order-of-reporting-multiple-hts-in-ace
4. CBP Form 7501 Instructions (rev. 11/26), Block 38, https://www.cbp.gov/sites/default/files/2026-11/cbp_form_7501.pdf
5. USITC HTS REST API search (9903.88.01, 9903.88.03, 9903.85, 9903.01.01, 9903.01.10, 9903.01.24, 9903.01.25, 9903.02), e.g. https://hts.usitc.gov/reststop/search?keyword=9903.01.25
6. CBP, IEEPA Duty Refunds (CAPE validation errors), https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-duty-refunds
7. CBP, Section 301 FAQs, https://www.cbp.gov/trade/programs-administration/entry-summary/section-301-trade-remedies/faqs
8. Executive Order 14289, Addressing Certain Tariffs on Imported Articles, 90 FR 18907 (2025-05-02), https://www.govinfo.gov/content/pkg/FR-2025-05-02/html/2025-07835.htm
9. CBP, IEEPA Frequently Asked Questions, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-faq
10. Executive Order 14195, 90 FR 9121 (2025-02-07), sec. 2(b), https://www.govinfo.gov/content/pkg/FR-2025-02-07/html/2025-02408.htm
11. CBP CSMS #67834313, Ending Collection of IEEPA Duties (2026-02-22), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/40b11c9
