# Country of origin and USMCA

## Key facts

- **Non-preferential origin.** Country of origin is the country of manufacture, production or growth; work in another country changes origin only if it is a **substantial transformation**. For goods of a USMCA country, the 19 CFR Part 102 rules decide origin for marking [1]. Imported articles must be marked with the English name of the country of origin [2].
- **IEEPA uses the same test.** For IEEPA duties CBP applies the substantial transformation analysis [3].
- **Preferential origin (USMCA).** A good originates if it is wholly obtained or produced in USMCA countries, produced exclusively from originating materials, or produced with non-originating materials that meet the product-specific rule in General Note 11 [4]. Product-specific rules are mostly tariff shifts (non-originating inputs must change classification) and some require a **regional value content** of at least 60% (transaction value method) or 50% (net cost method) [4]. RVC (transaction value) = (TV - VNM) / TV x 100 [4].
- **Claiming it.** The importer prefixes the HTS number on the entry summary with **"S" or "S+"** [5][6]. On the 7501 the SPI sits in column 31 immediately before the HTS number it applies to [7].
- **Certification of origin.** No prescribed format, but it must be in writing or electronic, in the importer's possession when the claim is made, and contain listed data: certifier role; certifier name and contacts; exporter; producer; importer; description; HTS classification to 6 or more digits; the origin criterion; invoice number (single shipment) or blanket period up to 12 months; and a signed certification statement [8]. The regulation lists 12 items plus the statement; the commonly cited "nine minimum data elements" figure comes from the agreement text (unverified here).
- **Missed claims.** If no claim was made at entry, the importer may file a post-importation claim within **1 year of importation** [9][10].
- **USMCA and the IEEPA fentanyl duties.** USMCA-qualifying goods of Canada and Mexico were excepted from the IEEPA Canada/Mexico duties effective **2025-03-07** (EO 14231, EO 14232), not for entries of 2025-03-04 to 2025-03-06 [3]. Exception headings: 9903.01.04 (Mexico) and 9903.01.14 (Canada) [3]. A 1520(d) claim can recover IEEPA duties paid on qualifying goods, filed via the ACE protest module, on paper, or on an FTA reconciliation entry [3]. The USMCA SPI may be used even on goods with a Free general rate, to claim the MPF exemption and the IEEPA exception [3].
- **USMCA and reciprocal duties.** Products of Canada and Mexico were excepted (9903.01.26, 9903.01.27) [3]. A China-origin good is subject to reciprocal duty even if it qualifies for USMCA [3].

## How it shows up in the data

- `entry_line.country_of_origin` (7501 Block 10, ISO code) [7], `entry_line.spi_code` (S, S+ or blank), `part_master.origin_country`.
- `entry_line.mid`: up to 15 characters, starting with the ISO origin code (Canada uses province codes such as XO, never "CA"), then letters from the manufacturer name, up to four digits from the street address, and three letters of the city [7].
- **Overpaid duty on a missed claim** = general rate x value + IEEPA Canada/Mexico duty (for entries on or after 2025-03-07) + MPF share. Recoverable only if the claim is filed within 1 year of entry [9].

## Common data quality issues

- Origin on the entry differs from `part_master.origin_country`.
- Missing MID, or MID country prefix inconsistent with origin (or "CA" used for Canada) [7].
- **USMCA-eligible lines without an S/S+ claim**, while IEEPA Canada/Mexico duty was paid.
- S/S+ claimed with a non-USMCA origin, or no certification on file [8].
- IEEPA USMCA exception claimed on entries dated 2025-03-04 to 2025-03-06 [3].
- Post-importation claims identified after the 1-year window closed.

## Sources

1. 19 CFR 134.1, https://www.ecfr.gov/current/title-19/section-134.1
2. 19 CFR 134.11, https://www.ecfr.gov/current/title-19/section-134.11
3. CBP, IEEPA Frequently Asked Questions, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-faq
4. USITC, HTSUS General Note 11 (USMCA), https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes
5. 19 CFR 182.11, https://www.ecfr.gov/current/title-19/section-182.11
6. USITC, HTSUS General Note 3(c)(i), https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes
7. CBP Form 7501 Instructions (rev. 11/26), Block 10, Block 13, Column 31, Appendix 2, https://www.cbp.gov/sites/default/files/2026-11/cbp_form_7501.pdf
8. 19 CFR 182.12, https://www.ecfr.gov/current/title-19/section-182.12
9. 19 CFR 182.31, https://www.ecfr.gov/current/title-19/section-182.31
10. 19 U.S.C. 1520(d), https://www.law.cornell.edu/uscode/text/19/1520
