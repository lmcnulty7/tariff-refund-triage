# HTSUS structure, rate columns and the General Rules of Interpretation

## Key facts

- **Harmonized System core.** About 5,000 article descriptions arranged in 97 chapters grouped into 21 sections; chapter 77 is reserved, and chapters 98 and 99 are reserved for national use (special programs, temporary duty changes) [1].
- **Digit levels.** 4-digit headings (first two digits = chapter), 6-digit subheadings (the internationally harmonized level), and national subdivisions beyond 6 digits, usually at 8 digits [1]. In the US the 8-digit subheading carries the legal rate; the 10-digit **statistical reporting number** adds a 2-digit statistical suffix, e.g. `0106.00.5010` [2]. Statistical suffixes and units of quantity are statistical annotations, not legal text [2].
- **What gets filed.** The 7501 requires the full 10-digit number with decimals, e.g. `4012.11.4000` [3].
- **Rate columns.** Column 1 "General" is the default rate. The "Special" subcolumn lists preference rates with program symbols (GSP A/A*/A+, USMCA S or S+, Korea KR, Australia AU, and others) [4]. Column 2 rates apply to products of Belarus, Cuba, North Korea and Russia [4].
- **GRIs, in order** [5]:
  1. Classification is by the terms of the headings and section/chapter notes; titles are for reference only.
  2. (a) Incomplete or unassembled articles with the essential character of the finished article are classified as the finished article. (b) A reference to a material includes mixtures and combinations of it.
  3. When goods fit two or more headings: (a) most specific description wins; (b) mixtures, composites and retail sets by the component giving essential character; (c) otherwise the heading last in numerical order.
  4. Goods not classifiable above go to the heading for the goods they are most akin to.
  5. Cases and packing: fitted cases entered with their articles, and normal packing, are classified with the goods.
  6. Subheadings are compared only with subheadings at the same level, applying rules 1 to 5 mutatis mutandis.
- **Additional U.S. Rules of Interpretation** [5]: principal use governs "use" provisions; "actual use" provisions require proof within 3 years of entry; a "parts" provision does not beat a specific provision for that part.
- **Binding rulings.** CBP issues rulings on prospective transactions under 19 CFR Part 177 [6]. A ruling binds CBP personnel until modified or revoked and may be cited for transactions with the same facts [7]. CBP publishes rulings through its rulings program and the CROSS search system [8]. On the 7501, the ruling number is reported under the HTS number with the prefix "RLNG", and each ruled item gets its own line [3].
- **Reasonable care.** Under 19 U.S.C. 1484 the importer of record must use reasonable care to classify and value goods [9]. CBP then fixes final classification and value; failure can bring penalties [10].

## How it shows up in the data

- `entry_line.hts10` (10-digit, Chapters 1 to 97) and `entry_tariff.hts_number` (base line plus any Chapter 98/99 lines). Chapter = `left(hts, 2)`; heading = 4; HS subheading = 6; tariff line = 8.
- `entry_tariff.rate_pct` comes from the General column unless an SPI on the line claims a Special rate (see `05_origin_and_usmca.md`).
- `part_master.expected_hts` is the client's own classification; reconciling it with filed HTS is a core check.
- The 8-digit level is the matching key for substitution drawback (see `06_drawback.md`).
- Ruling numbers would sit in a `ruling_number` attribute on the line when present.

## Common data quality issues

- **One part, several HTS codes** across entries (inconsistent classification, the most common audit finding). Detect by grouping on part number and counting distinct 10-digit codes.
- **Near-duplicate parts** with slightly different descriptions filed under different codes; fuzzy matching on description catches them.
- HTS codes not valid for the entry date's HTS revision, or stored without leading zeros (`401211400` instead of `4012114000`).
- Format drift: mixed dotted and undotted codes in one column.
- A Chapter 99 number stored as the base classification, or Chapter 1 to 97 rates applied to a Chapter 99 row.
- Special rate applied with no SPI on the line, or a column 2 rate on a non-column 2 origin [4].

## Sources

1. CBP, What Every Member of the Trade Community Should Know About: Tariff Classification (ICP, May 2004), https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/icp017r2_3_0.pdf
2. USITC, HTSUS General Notes, General Statistical Notes 2 and 3, https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes
3. CBP Form 7501 Instructions (rev. 11/26), Column 33, https://www.cbp.gov/sites/default/files/2026-11/cbp_form_7501.pdf
4. USITC, HTSUS General Note 3(b) and 3(c)(i), https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Notes
5. USITC, HTSUS General Rules of Interpretation and Additional U.S. Rules of Interpretation (Revision 23, 2026), https://hts.usitc.gov/reststop/file?release=currentRelease&filename=General%20Rules%20of%20Interpretation
6. 19 CFR 177.1, https://www.ecfr.gov/current/title-19/section-177.1
7. 19 CFR 177.9, https://www.ecfr.gov/current/title-19/section-177.9
8. CBP, Rulings and Legal Decisions, https://www.cbp.gov/trade/rulings
9. 19 U.S.C. 1484, https://www.law.cornell.edu/uscode/text/19/1484
10. CBP, What Every Member of the Trade Community Should Know About: Reasonable Care (ICP, Sept. 2017), https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/icprescare2017revision.pdf
