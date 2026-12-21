# Entry lifecycle: entry, entry summary, liquidation, protest, PSC

## Key facts

- **Two filings.** The entry (CBP Form 3461 or its electronic equivalent) secures release of the goods [1]. The entry summary (CBP Form 7501) is filed with estimated duties attached within **10 working days** after the time of entry, unless filed at the time of entry [2]. Estimated duties are deposited with the entry summary or through statement processing [3].
- **Entry types.** The first digit is the category (0 consumption, 1 informal, 2 warehouse) and the second the processing type: 01 free and dutiable, 02 quota/visa, 03 AD/CVD, 06 FTZ consumption, 08 duty deferral, 11 informal free and dutiable, 21 warehouse, 22 re-warehouse, 23 TIB, 26 FTZ admission, 31 warehouse withdrawal for consumption [4]. Informal entry covers shipments up to **$2,500**, except articles over $250 classified in Chapter 99 subchapters III and IV [5].
- **Entry number.** 11 characters: 3-character filer code, 7-digit number, 1 check digit [4].
- **Liquidation** is CBP's final computation of duties. An entry not liquidated within **1 year** of entry is deemed liquidated at the importer's asserted rate, value and amount [6][7]. CBP may extend in 1-year increments (CBP needs information, or the importer shows good cause), and an extended entry is deemed liquidated at **4 years** from entry [6][8]. Liquidation may also be suspended by statute or court order [6][8].
- **Typical timing.** CBP describes auto-liquidation as occurring on "the standard **314-day** cycle without CBP intervention", posted on Fridays [9]. ACE liquidations post weekly on Fridays [10]. For an extended entry, ACE adds one year to the entry date and auto-liquidates on the Friday before the 363rd day from that date [11].
- **Notice.** The bulletin notice of liquidation is posted on cbp.gov; the posting date is the legal date of liquidation and notices stay up at least 15 months. ABI filers get a courtesy notice that is not the legal notice [12].
- **Reliquidation.** CBP may voluntarily reliquidate within **90 days** of the original liquidation [13]. CBP's CAPE refund tool accepts entries liquidated within the preceding 80 days for this reason [14].
- **Protest.** Filed within **180 days** after liquidation (entries on or after 2004-12-18), on CBP Form 19 or electronically in ACE [15][16]. For those entries, a post-liquidation clerical error or mistake of fact can be corrected only by protest [17]. A suit contesting a denied protest must be filed at the Court of International Trade within 180 days of denial [18]; residual-jurisdiction actions have a 2-year limit [18].
- **Post Summary Correction (PSC).** Allowed only before liquidation, within **300 days** of entry and no later than **15 days** before scheduled liquidation, whichever is earlier; ACE rejects late PSCs. Exceptions apply when liquidation is extended or suspended. After liquidation the options are protest or prior disclosure [19]. CBP confirmed PSCs and protests can be used to claim IEEPA exemptions not claimed at entry [20].
- **Prior disclosure.** Disclosing a 19 U.S.C. 1592 violation before, or without knowledge of, a formal investigation, and tendering the lost duties [21], caps the penalty at interest for negligence and at 100% of lost duties for fraud [22].

## How it shows up in the data

| Concept | 7501 location | Table.field in this project |
|---|---|---|
| Entry number | Block 1 | `entry_header.entry_number` |
| Entry type | Block 2 | `entry_header.entry_type` (01, 11) |
| Summary date | Block 3 | derived, entry date + up to 10 working days |
| Port | Block 6 (DDPP) | `entry_header.port_code` |
| Entry date | Block 7 | `entry_header.entry_date` |
| Liquidation status and date | ACE / bulletin notice | `entry_header.liquidation_status`, `liquidation_date` |
| Extension | bulletin notice | `entry_header.extension_flag` |

Block references are from the CBP Form 7501 instructions [4]. Deadlines derive from these fields: PSC cutoff = min(entry_date + 300, scheduled_liq_date - 15); protest deadline = liquidation_date + 180; deemed liquidation = entry_date + 1 year (+1 year per extension, max 4).

## Common data quality issues

- Liquidation dates that are not Fridays, or more than 1 year after entry with no extension flag [7][10].
- Protest deadlines computed from entry date instead of liquidation date [15].
- PSC flags on entries already liquidated or past day 300 [19].
- Entry numbers with a bad check digit or wrong length [4].
- Informal (type 11) entries above $2,500, or carrying Chapter 99 lines over $250 [5].
- Liquidation status "liquidated" with a null date, or a date earlier than the entry date.

## Sources

1. 19 CFR 142.3, https://www.ecfr.gov/current/title-19/section-142.3
2. 19 CFR 142.12, https://www.ecfr.gov/current/title-19/section-142.12
3. 19 CFR 141.101, https://www.ecfr.gov/current/title-19/section-141.101
4. CBP Form 7501 Instructions (rev. 11/26), https://www.cbp.gov/sites/default/files/2026-11/cbp_form_7501.pdf
5. 19 CFR 143.21, https://www.ecfr.gov/current/title-19/section-143.21
6. 19 U.S.C. 1504, https://www.law.cornell.edu/uscode/text/19/1504
7. 19 CFR 159.11, https://www.ecfr.gov/current/title-19/section-159.11
8. 19 CFR 159.12, https://www.ecfr.gov/current/title-19/section-159.12
9. CBP Dec. 16-25, Electronic Notice of Liquidation, Customs Bulletin Vol. 50 No. 52 (2016-12-26), https://www.cbp.gov/sites/default/files/assets/documents/2016-Dec/Vol_50_No_52_title.pdf
10. CBP ACE Entry Summary Business Process Document v12.0, ch. 9, https://www.cbp.gov/sites/default/files/assets/documents/2023-Dec/CBP%20Publication%20No.%203499-1223%20-%20ACE%20ESBP%20Document%20External%20Version%2012.0.pdf
11. CBP CAMS #46611067 (2021-03-15), https://content.govdelivery.com/accounts/USDHSCBP/bulletins/2c73a7b
12. 19 CFR 159.9, https://www.ecfr.gov/current/title-19/section-159.9
13. 19 U.S.C. 1501, https://www.law.cornell.edu/uscode/text/19/1501
14. CBP, IEEPA Duty Refunds, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-duty-refunds
15. 19 U.S.C. 1514, https://www.law.cornell.edu/uscode/text/19/1514
16. 19 CFR 174.12, https://www.ecfr.gov/current/title-19/section-174.12
17. 19 CFR 173.4, https://www.ecfr.gov/current/title-19/section-173.4
18. 28 U.S.C. 2636, https://www.law.cornell.edu/uscode/text/28/2636
19. CBP, Post Summary Correction, https://www.cbp.gov/trade/programs-administration/entry-summary/post-summary-correction
20. CBP, IEEPA Frequently Asked Questions, https://www.cbp.gov/trade/programs-administration/trade-remedies/ieepa-faq
21. 19 CFR 162.74, https://www.ecfr.gov/current/title-19/section-162.74
22. 19 U.S.C. 1592, https://www.law.cornell.edu/uscode/text/19/1592
