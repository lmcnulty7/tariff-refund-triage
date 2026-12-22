# The 2026 tariff stack: Section 122, Section 301 and Section 232

**Status, 2026-12-20:** built. The engine is `src/common/tariff_stack.py`; the synthetic data runs to 2026-12-18 and carries these layers; four validation checks compare filings with the rules.

All entry data in this project is synthetic. The rules below are real and were read on 2026-12-20 from the documents cited; copies are in `data/raw/tariff_stack/`. The machine-readable version is `config/tariff_stack.yaml`.

## Key facts

- **Three regimes in one year.** IEEPA duties stopped for goods entered on or after 2026-02-24. A 10% Section 122 surcharge ran from 2026-02-24 through 2026-07-23 [1][2]. Section 301 duties on 60 economies ("forced labor") started 2026-07-24 [3][4], two days after a separate 25% Section 301 duty on Brazil [5]. Section 232 runs throughout and switches the other three off for the goods it covers.
- **Section 122** [1][2]. Heading 9903.03.01, 10% on products of every country. Exemption headings 9903.03.02 to .11. The ones that matter here: an annex list of products (.03), Section 232 goods (.06) and products of Canada or Mexico entered free of duty under USMCA (.07, .08). The proclamation says the surcharge "shall not apply in addition to tariffs imposed under section 232" [2]. Drawback is available [1].
- **Section 301, forced labor** [3][4]. Headings 9903.05.20 to .84, one or two per economy. Three shapes:
  - a flat 10% for 17 economies, including Canada, Mexico and India;
  - a flat 12.5% for 38, including China, Vietnam and Brazil;
  - a cap that includes the column 1 rate for five: 10% for the EU and Taiwan, 12.5% for Japan, South Korea and Switzerland. If the column 1 rate is below the cap, the additional duty tops it up to the cap; at or above the cap there is no additional duty and a separate zero-duty heading is filed.
- **Exemptions from the forced-labor duty** [4]: a product list for every economy (9903.05.86), Section 232 goods (9903.05.90, a named list of Section 232 headings), and products of Canada or Mexico entered free of duty under USMCA (.93, .94). A missed USMCA claim therefore costs the 10% as well as the base duty.
- **Section 301, Brazil** [5]. Heading 9903.05.01, 25% on products of Brazil from 2026-07-22, with its own product list (9903.05.03) and Section 232 exemption (9903.05.07). Brazilian goods pay it and the 12.5% forced-labor duty: each notice keeps its products "subject to" other duties and neither exempts the other (confidence medium).
- **Drawback.** Section 122: available [1]. Both 2026 Section 301 actions: eligible; CBP's ACE rejected such claims from 2026-08-12 until a correction on 2026-08-18 [6]. Section 232 auto parts: none [7]. Section 232 metals: manufacturing claims only, under conditions [9].
- **Section 232 auto parts** [7][8]. Heading 9903.94.05, 25% on parts of passenger vehicles and light trucks classifiable in the provisions listed in U.S. note 33(g). Parts eligible for USMCA treatment file 9903.94.06 at 0%. Parts of Japan, the EU and South Korea are capped at 15% including the column 1 rate, with the same two-heading shape as the forced-labor caps. A good subject to the auto parts tariff is not subject to the metals tariff.
- **Section 232 metals** [9][10]. Since 2026-04-06 the duty is on the full customs value: 50% under 9903.82.02 (Annex I-A, including Chapter 73 fasteners) and 25% under 9903.82.09 (Annex I-B derivatives). Outside Chapters 72, 73, 74 and 76, goods with less than 15% metal by weight pay nothing. A June proclamation added products from 2026-06-08.
- **Order on the entry line** [1][11]: Chapter 98, Chapter 99 additional duties, then trade remedies in the order Section 301, Section 122, Section 232, then the Chapter 1 to 97 number.

## How it shows up in the data

- `entry_tariff` gets one row per Chapter 99 heading, including zero-duty exemption and cap headings, as on an ACE entry summary.
- `data/reference/stack_scope.csv` says, for each HTS code, whether it is a Section 232 auto part or metal article and whether it is on an annex exemption list. It is built from CBP's own product lists by `src/refdata/stack_scope.py`.
- `data/reference/stack_ch99.csv` lists all 90 headings with the cached document each was found in.

## Worked examples

Each line has an entered value of $10,000. "Base" is the column 1 duty on the Chapter 1 to 97 row. These are the cases `tests/test_tariff_stack.py` checks.

| # | Line | Entered | Layers | Additional duty | Total duty |
|---|---|---|---|---:|---:|
| 1 | China, coffee maker 8516.71.0060 (base 3.7%) | 2026-03-10 | base $370; China 301 9903.88.01 25% $2,500; Section 122 9903.03.01 10% $1,000 | $3,500 | $3,870 |
| 2 | Same line | 2026-02-23 | IEEPA rows per the round 1 schedule; no 9903.03.01 | | |
| 3 | Same line | 2026-02-24 and 2026-07-23 | Section 122 applies; no IEEPA | | |
| 4 | Same line | 2026-07-24 | no Section 122; base $370; China 301 $2,500; forced labor 9903.05.31 12.5% $1,250 | $3,750 | $4,120 |
| 5 | Mexico, lamp 9405.21.6010 (base 6%), USMCA claimed | 2026-03-10 | base $0; 9903.03.08 exemption $0 | $0 | $0 |
| 6 | Mexico, same lamp, no USMCA claim | 2026-03-10 | base $600; Section 122 $1,000 | $1,000 | $1,600 |
| 7 | Vietnam, laptop 8471.30.0100 (base free) | 2026-05-01 | 9903.03.03 annex exemption $0 | $0 | $0 |
| 8 | Germany, steel bolt 7318.15.8069 (base 8.5%) | 2026-05-01 | base $850; Section 232 metals 9903.82.02 50% $5,000; 9903.03.06, so no Section 122 | $5,000 | $5,850 |
| 9 | Vietnam, sweater 6110.20.2069 (base 16.5%) | 2026-08-15 | base $1,650; forced labor 9903.05.84 12.5% $1,250 | $1,250 | $2,900 |
| 10 | India, mug 6912.00.4400 (base 10%) | 2026-08-15 | base $1,000; forced labor 9903.05.44 10% $1,000 | $1,000 | $2,000 |
| 11 | Germany, lamp (base 6%) | 2026-08-15 | base $600; cap 10% less 6% = 4%: 9903.05.39 $400 | $400 | $1,000 |
| 12 | Germany, sweater (base 16.5%, above the cap) | 2026-08-15 | base $1,650; 9903.05.38 $0 | $0 | $1,650 |
| 13 | Germany, mug (base 10%, exactly at the cap) | 2026-08-15 | base $1,000; 9903.05.38 $0 | $0 | $1,000 |
| 14 | Japan, lamp (base 6%) | 2026-08-15 | base $600; cap 12.5% less 6% = 6.5%: 9903.05.49 $650 | $650 | $1,250 |
| 15 | South Korea, footwear 6404.19.3760 (base 12.5%, at the cap) | 2026-08-15 | base $1,250; 9903.05.70 $0 | $0 | $1,250 |
| 16 | Taiwan, toy 9503.00.0090 (base free) | 2026-08-15 | cap 10% less 0%: 9903.05.76 $1,000 | $1,000 | $1,000 |
| 17 | Brazil, mug (base 10%) | 2026-08-15 | base $1,000; Brazil 301 9903.05.01 25% $2,500; forced labor 9903.05.27 12.5% $1,250 | $3,750 | $4,750 |
| 18 | Brazil, mug | 2026-07-22 | base $1,000; Brazil 301 $2,500; Section 122 $1,000 (its last two days) | $3,500 | $4,500 |
| 19 | Mexico, lamp, USMCA claimed | 2026-08-15 | base $0; 9903.05.94 $0 | $0 | $0 |
| 20 | Mexico, lamp, no USMCA claim | 2026-08-15 | base $600; forced labor 9903.05.55 10% $1,000 | $1,000 | $1,600 |
| 21 | Vietnam, laptop | 2026-08-15 | 9903.05.86 annex exemption $0 | $0 | $0 |
| 22 | China, brake part 8708.30.5090 (base 2.5%) | 2026-08-15 | base $250; China 301 9903.88.03 25% $2,500; Section 232 auto parts 9903.94.05 25% $2,500; 9903.05.90, so no forced-labor duty | $5,000 | $5,250 |
| 23 | Japan, brake part | 2026-08-15 | base $250; cap 15% less 2.5% = 12.5%: 9903.94.43 $1,250; 9903.05.90 | $1,250 | $1,500 |
| 24 | Germany, brake part | 2026-03-10 | base $250; 9903.94.53 $1,250; 9903.03.06, so no Section 122 | $1,250 | $1,500 |
| 25 | Mexico, brake part, USMCA claimed | 2026-08-15 | base $0; 9903.94.06 0%; no forced-labor duty | $0 | $0 |
| 26 | Mexico, brake part, no USMCA claim | 2026-08-15 | base $250; Section 232 auto parts 25% $2,500; 9903.05.90 | $2,500 | $2,750 |
| 27 | India, steel bolt (base 8.5%) | 2026-08-15 | base $850; Section 232 metals 50% $5,000; 9903.05.90 | $5,000 | $5,850 |
| 28 | China, camshaft 8483.10.1010 (base 2.5%) | 2026-08-15 | base $250; China 301 9903.88.01 $2,500; Section 232 metals 9903.82.09 25% $2,500; 9903.05.90 | $5,000 | $5,250 |
| 29 | China, steel shelving 9403.20.0075 (base free) | 2026-05-15 | not yet on the metals list: China 301 9903.88.03 $2,500; Section 122 $1,000 | $3,500 | $3,500 |
| 30 | Same line | 2026-06-15 | on the list from 2026-06-08: China 301 $2,500; Section 232 metals 25% $2,500; 9903.03.06, no Section 122 | $5,000 | $5,000 |
| 31 | Germany, steel bolt | 2026-03-10 | before 2026-04-06, not modeled as Section 232: base $850; Section 122 $1,000 | $1,000 | $1,850 |
| 32 | Kenya, mug (not one of the 60 economies) | 2026-08-15 | base $1,000; no additional duty | $0 | $1,000 |

## Legal status, read on 2026-12-21

- **Section 122.** Ended 2026-07-23. Held unlawful on 2026-05-07 for three importers only, and that judgment is stayed on appeal; see `12_section_122_refunds.md`.
- **Section 301, forced labor.** In force and under challenge at the Court of International Trade. Importers sued on 2026-07-24 (No. 26-03345) and 25 states on 2026-08-03 (No. 26-03467); both complaints ask the court to set the action aside and order refunds [12][13]. The court's list of slip opinions had no decision in these cases on 2026-12-21 [14]. A press report says the cases were consolidated and argued before three judges on 2026-09-30; that was not confirmed from a court document [15]. Nothing is sized as recoverable.
- **Section 301, Brazil.** In force. A web search found no court challenge.
- **Section 301, China, and Section 232.** In force. Court challenges were not researched.

## Common data quality issues

- A Section 232 duty row and a forced-labor duty row on the same line (the exemption heading 9903.05.90 should replace the second).
- 9903.03.01 on an entry dated before 2026-02-24 or after 2026-07-23.
- A capped economy charged the flat rate, so base plus additional duty exceeds the cap.
- A covered economy's line dated on or after 2026-07-24 with no 9903.05 row at all.
- A Canada or Mexico line that paid the 10% because the USMCA claim was not made.

## What is simplified here

- Section 232 is modeled from 2026-02-24 only (auto parts) and from 2026-04-06 (metals). Before the April proclamation the metals headings charged derivatives on metal content, which the synthetic data does not carry; in those six weeks metals goods carry Section 122 on full value and no Section 232 row. This understates duty.
- The 15% metal-weight test is assumed met for Annex I-B goods. Use-based exemptions (civil aircraft, pharmaceutical use), in-transit goods, Chapter 98, the import adjustment offset and the economy-specific product lists are not modeled.
- Capped duties are filed as base duty on the Chapter 1 to 97 row plus the difference on the Chapter 99 row. CBP's default instruction for deal-partner auto parts is the reverse (the full 15% on the Chapter 99 row and zero on the product row), with this form allowed when drawback may be claimed [8].
- The China Section 301 duty stays assigned by HTS chapter, as in round 1.
- Headings were checked against the CBP and Federal Register documents, not the live HTS: the USITC API refused requests on 2026-12-20.

## Sources

1. CBP, CSMS 67844987, Imposing Temporary Section 122 Duties (2026-02-23), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/40b3b7b
2. Proclamation 11012 of 2026-02-20, 91 FR 9339, https://www.federalregister.gov/documents/2026/02/25/2026-03824/imposing-a-temporary-import-surcharge-to-address-fundamental-international-payments-problems
3. USTR, Notice of Actions in Section 301 Investigations (forced labor), 91 FR 47318, https://www.federalregister.gov/documents/2026/07/28/2026-15181/notice-of-actions-in-section-301-investigations-of-acts-policies-and-practices-of-various-economies
4. CBP, CSMS 69326983, Section 301 Forced Labor Import Duties (2026-07-23), with the Forced Labor HTS List, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/421d887
5. CBP, CSMS 69302472, Section 301 Duties on Certain Products from Brazil; 91 FR 45516, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/42178c8
6. CBP, CSMS 69567203 (2026-08-18), correcting CSMS 69535943, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/42582e3
7. CBP, CSMS 64913145, Import Duties on Certain Automobile Parts, with the Automobile Parts HTS List, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3de7ef9
8. CBP, CSMS 66242844 (Japan), 66336270 (EU), 66987366 (South Korea) and 65236574 (priority order), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/3f2c91c
9. Proclamation 11021 of 2026-04-02, 91 FR 18201, https://www.federalregister.gov/documents/full_text/html/2026/04/09/2026-06960.html
10. CBP, CSMS 68253075 and CSMS 68855869 (June adjustment, Proclamation 11032, 91 FR 34085), with the Metals HTS List, https://content.govdelivery.com/accounts/USDHSCBP/bulletins/41aa83d
11. CBP, CSMS 69668138, order of reporting (2026-08-27), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/4270d2a
12. Complaint, Burlap and Barrel, Inc. v. Greer, Court of International Trade No. 26-03345 (filed 2026-07-24), copy on a docket mirror, https://storage.courtlistener.com/recap/gov.uscourts.cit.21433/gov.uscourts.cit.21433.2.0.pdf
13. Complaint, State of Oregon et al. v. Trump, Court of International Trade No. 26-03467 (filed 2026-08-03), copy on a plaintiff state's site, https://oag.ca.gov/system/files/attachments/press-docs/tariffs-section-301-states-complaint-ecf-2.pdf
14. Court of International Trade, slip opinions (26-01 to 26-158 on 2026-12-21), https://www.cit.uscourts.gov/slip-opinions
15. CNBC, report of the hearing (2026-09-30), https://www.cnbc.com/2026/09/30/trump-tariffs-trade-lawsuit.html
